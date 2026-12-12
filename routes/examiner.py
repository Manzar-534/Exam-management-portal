from datetime import datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from forms_validation import (
    can_modify_slot,
    is_slot_creation_open,
    parse_date,
    parse_time,
    role_required,
)
from models import (
    Booking,
    EvaluationScore,
    ExamExaminer,
    Examination,
    ExaminationSlot,
    db,
)

examiner_bp = Blueprint("examiner", __name__)


def _get_assigned_exams(examiner_id: int):
    return (
        Examination.query.join(ExamExaminer, ExamExaminer.exam_id == Examination.id)
        .filter(ExamExaminer.examiner_id == examiner_id)
        .order_by(Examination.created_at.desc())
        .all()
    )


@examiner_bp.route("/dashboard")
@role_required("examiner")
def dashboard():
    assigned_exams = _get_assigned_exams(current_user.id)
    my_slots = (
        ExaminationSlot.query.filter_by(examiner_id=current_user.id)
        .order_by(ExaminationSlot.date.asc(), ExaminationSlot.start_time.asc())
        .all()
    )
    my_bookings = (
        Booking.query.join(ExaminationSlot, Booking.slot_id == ExaminationSlot.id)
        .filter(
            ExaminationSlot.examiner_id == current_user.id,
            Booking.status.in_(["Booked", "Completed"]),
        )
        .all()
    )
    pending_evaluations = [b for b in my_bookings if b.status == "Booked"]

    stats = {
        "assigned_exams": len(assigned_exams),
        "created_slots": len(my_slots),
        "students_booked": len(my_bookings),
        "pending_evaluations": len(pending_evaluations),
    }
    return render_template(
        "examiner/dashboard.html",
        stats=stats,
        assigned_exams=assigned_exams,
        my_slots=my_slots[:6],
        pending_evaluations=pending_evaluations[:6],
    )


# ---------------------------------------------------------------------------
# Examination Slot CRUD (Restricted to Slot Creation Period & Pre-Booking)
# ---------------------------------------------------------------------------
@examiner_bp.route("/slots")
@role_required("examiner")
def slots():
    my_slots = (
        ExaminationSlot.query.filter_by(examiner_id=current_user.id)
        .order_by(ExaminationSlot.date.desc(), ExaminationSlot.start_time.asc())
        .all()
    )
    assigned_exams = _get_assigned_exams(current_user.id)
    open_exams = [e for e in assigned_exams if is_slot_creation_open(e)[0]]

    # Precompute editability flags for Jinja2 templates
    slot_editable = {s.id: can_modify_slot(s)[0] for s in my_slots}
    return render_template(
        "examiner/slots.html",
        slots=my_slots,
        open_exams=open_exams,
        slot_editable=slot_editable,
    )


@examiner_bp.route("/slots/new", methods=["GET", "POST"])
@role_required("examiner")
def create_slot():
    assigned_exams = _get_assigned_exams(current_user.id)
    open_exams = [e for e in assigned_exams if is_slot_creation_open(e)[0]]
    preselected_exam_id = request.args.get("exam_id", type=int)

    if request.method == "POST":
        exam_id = request.form.get("exam_id", type=int)
        slot_date = parse_date(request.form.get("date", ""))
        start_time = parse_time(request.form.get("start_time", ""))
        end_time = parse_time(request.form.get("end_time", ""))
        max_capacity = request.form.get("max_capacity", type=int)
        venue = request.form.get("venue", "").strip() or "Online / Assigned Room"

        exam = db.session.get(Examination, exam_id)
        is_assigned = (
            ExamExaminer.query.filter_by(
                exam_id=exam_id, examiner_id=current_user.id
            ).first()
            is not None
        )

        if not exam or not is_assigned:
            flash("You can only create slots for examinations assigned to you.", "danger")
            return render_template(
                "examiner/slot_form.html",
                slot=None,
                open_exams=open_exams,
                preselected_exam_id=exam_id,
                form=request.form,
            )

        allowed, reason = is_slot_creation_open(exam)
        if not allowed:
            flash(reason, "danger")
            return redirect(url_for("examiner.slots"))

        if (
            not slot_date
            or not start_time
            or not end_time
            or start_time >= end_time
            or not max_capacity
            or max_capacity <= 0
        ):
            flash(
                "Please enter a valid date, start time before end time, and positive capacity.",
                "danger",
            )
            return render_template(
                "examiner/slot_form.html",
                slot=None,
                open_exams=open_exams,
                preselected_exam_id=exam_id,
                form=request.form,
            )

        # Prevent overlapping slots for the same examiner on the same date
        overlap = ExaminationSlot.query.filter(
            ExaminationSlot.examiner_id == current_user.id,
            ExaminationSlot.date == slot_date,
            ExaminationSlot.status != "Cancelled",
            ExaminationSlot.start_time < end_time,
            ExaminationSlot.end_time > start_time,
        ).first()
        if overlap:
            flash(
                "This time overlaps with another slot you already created on the same date.",
                "danger",
            )
            return render_template(
                "examiner/slot_form.html",
                slot=None,
                open_exams=open_exams,
                preselected_exam_id=exam_id,
                form=request.form,
            )

        slot = ExaminationSlot(
            exam_id=exam.id,
            examiner_id=current_user.id,
            date=slot_date,
            start_time=start_time,
            end_time=end_time,
            max_capacity=max_capacity,
            available_seats=max_capacity,
            status="Available",
            venue=venue,
        )
        db.session.add(slot)
        db.session.commit()
        flash("Examination slot created successfully.", "success")
        return redirect(url_for("examiner.slots"))

    return render_template(
        "examiner/slot_form.html",
        slot=None,
        open_exams=open_exams,
        preselected_exam_id=preselected_exam_id,
        form={},
    )


@examiner_bp.route("/slots/<int:slot_id>/edit", methods=["GET", "POST"])
@role_required("examiner")
def edit_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)
    if slot.examiner_id != current_user.id:
        abort(403)

    allowed, reason = can_modify_slot(slot)
    if not allowed:
        flash(reason, "warning")
        return redirect(url_for("examiner.slots"))

    if request.method == "POST":
        slot_date = parse_date(request.form.get("date", ""))
        start_time = parse_time(request.form.get("start_time", ""))
        end_time = parse_time(request.form.get("end_time", ""))
        max_capacity = request.form.get("max_capacity", type=int)
        venue = request.form.get("venue", "").strip() or "Online / Assigned Room"

        if (
            not slot_date
            or not start_time
            or not end_time
            or start_time >= end_time
            or not max_capacity
            or max_capacity <= 0
        ):
            flash(
                "Please enter a valid date, start time before end time, and positive capacity.",
                "danger",
            )
            return render_template(
                "examiner/slot_form.html",
                slot=slot,
                open_exams=[slot.examination],
                preselected_exam_id=slot.exam_id,
                form=request.form,
            )

        slot.date = slot_date
        slot.start_time = start_time
        slot.end_time = end_time
        slot.max_capacity = max_capacity
        slot.venue = venue
        slot.sync_availability()
        db.session.commit()
        flash("Examination slot updated.", "success")
        return redirect(url_for("examiner.slots"))

    return render_template(
        "examiner/slot_form.html",
        slot=slot,
        open_exams=[slot.examination],
        preselected_exam_id=slot.exam_id,
        form={},
    )


@examiner_bp.route("/slots/<int:slot_id>/delete", methods=["POST"])
@role_required("examiner")
def delete_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)
    if slot.examiner_id != current_user.id:
        abort(403)

    allowed, reason = can_modify_slot(slot)
    if not allowed:
        flash(reason, "warning")
        return redirect(url_for("examiner.slots"))

    db.session.delete(slot)
    db.session.commit()
    flash("Examination slot removed.", "info")
    return redirect(url_for("examiner.slots"))


# ---------------------------------------------------------------------------
# View Booked Students & Rubric Evaluation
# ---------------------------------------------------------------------------
@examiner_bp.route("/booked-students")
@role_required("examiner")
def booked_students():
    slot_id = request.args.get("slot_id", type=int)
    query = Booking.query.join(
        ExaminationSlot, Booking.slot_id == ExaminationSlot.id
    ).filter(
        ExaminationSlot.examiner_id == current_user.id,
        Booking.status.in_(["Booked", "Completed"]),
    )
    if slot_id:
        query = query.filter(Booking.slot_id == slot_id)

    bookings = query.order_by(Booking.booking_date.desc()).all()
    my_slots = (
        ExaminationSlot.query.filter_by(examiner_id=current_user.id)
        .order_by(ExaminationSlot.date.desc())
        .all()
    )
    return render_template(
        "examiner/booked_students.html",
        bookings=bookings,
        my_slots=my_slots,
        selected_slot_id=slot_id,
    )


@examiner_bp.route("/evaluate/<int:booking_id>", methods=["GET", "POST"])
@role_required("examiner")
def evaluate_student(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    # Core security rule: examiners can evaluate ONLY students booked into their own slots
    if booking.slot.examiner_id != current_user.id:
        abort(403)

    if booking.status == "Cancelled":
        flash("Cannot evaluate a cancelled booking.", "warning")
        return redirect(url_for("examiner.booked_students"))

    exam = booking.examination
    rubrics = exam.rubrics
    existing_scores = {s.rubric_id: s for s in booking.evaluation_scores}

    if request.method == "POST":
        remarks = request.form.get("remarks", "").strip()

        if rubrics:
            total = 0.0
            parsed_scores = []
            for rubric in rubrics:
                raw_mark = request.form.get(f"rubric_{rubric.id}", type=float)
                comment = request.form.get(f"comment_{rubric.id}", "").strip()
                if raw_mark is None or raw_mark < 0 or raw_mark > rubric.max_marks:
                    flash(
                        f"Marks for '{rubric.criterion_name}' must be between 0 and {rubric.max_marks}.",
                        "danger",
                    )
                    return render_template(
                        "examiner/evaluate.html",
                        booking=booking,
                        exam=exam,
                        rubrics=rubrics,
                        existing_scores=existing_scores,
                    )
                total += raw_mark
                parsed_scores.append((rubric, raw_mark, comment))

            # Save or update rubric scores
            for rubric, awarded, comment in parsed_scores:
                score_obj = existing_scores.get(rubric.id)
                if score_obj:
                    score_obj.marks_awarded = awarded
                    score_obj.comment = comment
                else:
                    db.session.add(
                        EvaluationScore(
                            booking_id=booking.id,
                            rubric_id=rubric.id,
                            marks_awarded=awarded,
                            comment=comment,
                        )
                    )
            booking.total_marks = min(round(total, 2), exam.max_marks)
        else:
            raw_total = request.form.get("total_marks", type=float)
            if raw_total is None or raw_total < 0 or raw_total > exam.max_marks:
                flash(
                    f"Total marks must be between 0 and {exam.max_marks}.",
                    "danger",
                )
                return render_template(
                    "examiner/evaluate.html",
                    booking=booking,
                    exam=exam,
                    rubrics=rubrics,
                    existing_scores=existing_scores,
                )
            booking.total_marks = round(raw_total, 2)

        booking.remarks = remarks
        booking.status = "Completed"
        booking.evaluated_at = datetime.utcnow()
        db.session.commit()

        flash(
            f"Evaluation submitted for {booking.student.full_name} "
            f"({booking.total_marks} / {exam.max_marks}).",
            "success",
        )
        return redirect(url_for("examiner.booked_students"))

    return render_template(
        "examiner/evaluate.html",
        booking=booking,
        exam=exam,
        rubrics=rubrics,
        existing_scores=existing_scores,
    )

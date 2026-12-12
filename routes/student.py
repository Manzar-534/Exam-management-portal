from datetime import date
from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user
from sqlalchemy import or_

from forms_validation import EXAM_TYPES, is_booking_open, role_required
from models import Booking, Course, Examination, ExaminationSlot, db

student_bp = Blueprint("student", __name__)


@student_bp.route("/dashboard")
@role_required("student")
def dashboard():
    available_exams = (
        Examination.query.filter_by(status="Booking Open")
        .order_by(Examination.slot_booking_end.asc())
        .all()
    )
    available_slots = (
        ExaminationSlot.query.join(Examination)
        .filter(
            Examination.status == "Booking Open",
            ExaminationSlot.status == "Available",
            ExaminationSlot.available_seats > 0,
        )
        .order_by(ExaminationSlot.date.asc(), ExaminationSlot.start_time.asc())
        .all()
    )
    my_bookings = (
        Booking.query.filter_by(student_id=current_user.id)
        .order_by(Booking.booking_date.desc())
        .all()
    )
    upcoming_bookings = [
        b
        for b in my_bookings
        if b.status == "Booked" and b.slot.date >= date.today()
    ]
    published_results = [
        b
        for b in my_bookings
        if b.status == "Completed" and b.examination.results_published
    ]

    stats = {
        "available_exams": len(available_exams),
        "available_slots": len(available_slots),
        "booked_slots": sum(1 for b in my_bookings if b.status == "Booked"),
        "published_results": len(published_results),
    }

    return render_template(
        "student/dashboard.html",
        stats=stats,
        available_exams=available_exams[:5],
        upcoming_bookings=upcoming_bookings[:5],
        published_results=published_results[:5],
    )


# ---------------------------------------------------------------------------
# Search, Filter & View Available Examinations and Slots
# ---------------------------------------------------------------------------
@student_bp.route("/examinations")
@role_required("student")
def examinations():
    q = request.args.get("q", "").strip()
    course_id = request.args.get("course_id", type=int)
    exam_type = request.args.get("exam_type", "").strip()
    status_filter = request.args.get("status", "").strip()

    query = Examination.query.join(Course)
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            or_(
                Examination.exam_name.ilike(like_q),
                Course.course_name.ilike(like_q),
                Course.course_code.ilike(like_q),
            )
        )
    if course_id:
        query = query.filter(Examination.course_id == course_id)
    if exam_type in EXAM_TYPES:
        query = query.filter(Examination.exam_type == exam_type)
    if status_filter:
        query = query.filter(Examination.status == status_filter)
    else:
        query = query.filter(Examination.status != "Draft")

    exams = query.order_by(Examination.slot_booking_end.asc()).all()
    courses = Course.query.filter_by(status="Active").order_by(Course.course_code).all()

    active_exam_ids = {
        b.exam_id
        for b in Booking.query.filter(
            Booking.student_id == current_user.id,
            Booking.status.in_(["Booked", "Completed"]),
        ).all()
    }

    return render_template(
        "student/examinations.html",
        exams=exams,
        courses=courses,
        exam_types=EXAM_TYPES,
        active_exam_ids=active_exam_ids,
        filters={
            "q": q,
            "course_id": course_id,
            "exam_type": exam_type,
            "status": status_filter,
        },
    )


@student_bp.route("/examinations/<int:exam_id>/slots")
@role_required("student")
def exam_slots(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    slots = (
        ExaminationSlot.query.filter_by(exam_id=exam.id)
        .order_by(ExaminationSlot.date.asc(), ExaminationSlot.start_time.asc())
        .all()
    )
    existing_booking = Booking.query.filter(
        Booking.student_id == current_user.id,
        Booking.exam_id == exam.id,
        Booking.status.in_(["Booked", "Completed"]),
    ).first()
    booking_open, booking_reason = is_booking_open(exam)

    return render_template(
        "student/exam_slots.html",
        exam=exam,
        slots=slots,
        existing_booking=existing_booking,
        booking_open=booking_open,
        booking_reason=booking_reason,
    )


@student_bp.route("/slots/<int:slot_id>/book", methods=["POST"])
@role_required("student")
def book_slot(slot_id):
    slot = db.get_or_404(ExaminationSlot, slot_id)
    exam = slot.examination

    # 1. Check booking period
    booking_open, reason = is_booking_open(exam)
    if not booking_open:
        flash(reason, "danger")
        return redirect(url_for("student.exam_slots", exam_id=exam.id))

    # 2. Prevent duplicate booking for the same examination
    duplicate = Booking.query.filter(
        Booking.student_id == current_user.id,
        Booking.exam_id == exam.id,
        Booking.status.in_(["Booked", "Completed"]),
    ).first()
    if duplicate:
        flash(
            "You already have an active or completed booking for this examination.",
            "warning",
        )
        return redirect(url_for("student.exam_slots", exam_id=exam.id))

    # 3. Prevent overbooking beyond capacity
    slot.sync_availability()
    if slot.status != "Available" or slot.available_seats <= 0:
        flash("This examination slot is already full or unavailable.", "danger")
        return redirect(url_for("student.exam_slots", exam_id=exam.id))

    booking = Booking(
        student_id=current_user.id,
        slot_id=slot.id,
        exam_id=exam.id,
        status="Booked",
    )
    db.session.add(booking)
    db.session.flush()

    # 4. Automatically close slot (status='Full') when capacity is reached
    slot.sync_availability()
    db.session.commit()

    flash(
        f"Slot booked for '{exam.exam_name}' on {slot.date} "
        f"({slot.start_time.strftime('%H:%M')} - {slot.end_time.strftime('%H:%M')}).",
        "success",
    )
    return redirect(url_for("student.bookings"))


@student_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@role_required("student")
def cancel_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    if booking.student_id != current_user.id:
        abort(403)

    if booking.status != "Booked":
        flash("Only active bookings can be cancelled.", "warning")
        return redirect(url_for("student.bookings"))

    # Allow cancellation only before booking deadline
    booking_open, reason = is_booking_open(booking.examination)
    if not booking_open:
        flash(f"Cancellation not allowed: {reason}", "danger")
        return redirect(url_for("student.bookings"))

    booking.status = "Cancelled"
    db.session.flush()
    booking.slot.sync_availability()
    db.session.commit()

    flash("Your booking has been cancelled and the seat released.", "info")
    return redirect(url_for("student.bookings"))


# ---------------------------------------------------------------------------
# Booking History, Schedule, Published Results & Scorecard Download
# ---------------------------------------------------------------------------
@student_bp.route("/bookings")
@role_required("student")
def bookings():
    all_bookings = (
        Booking.query.filter_by(student_id=current_user.id)
        .order_by(Booking.booking_date.desc())
        .all()
    )
    cancellable = {
        b.id: (b.status == "Booked" and is_booking_open(b.examination)[0])
        for b in all_bookings
    }
    return render_template(
        "student/bookings.html",
        bookings=all_bookings,
        cancellable=cancellable,
    )


@student_bp.route("/results")
@role_required("student")
def results():
    completed_bookings = (
        Booking.query.filter_by(student_id=current_user.id, status="Completed")
        .order_by(Booking.evaluated_at.desc())
        .all()
    )
    published = [b for b in completed_bookings if b.examination.results_published]
    unpublished_count = len(completed_bookings) - len(published)
    return render_template(
        "student/results.html",
        results=published,
        unpublished_count=unpublished_count,
    )


@student_bp.route("/results/<int:booking_id>/scorecard")
@role_required("student")
def scorecard(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    if booking.student_id != current_user.id:
        abort(403)
    if booking.status != "Completed" or not booking.examination.results_published:
        flash("Scorecard is available only after results are published.", "warning")
        return redirect(url_for("student.results"))

    if request.args.get("download") == "1":
        html = render_template("student/scorecard_download.html", booking=booking)
        filename = f"scorecard_exam_{booking.exam_id}_student_{booking.student_id}.html"
        return Response(
            html,
            mimetype="text/html",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )

    return render_template("student/scorecard.html", booking=booking)


# ---------------------------------------------------------------------------
# Student Profile Editing
# ---------------------------------------------------------------------------
@student_bp.route("/profile", methods=["GET", "POST"])
@role_required("student")
def profile():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        contact_details = request.form.get("contact_details", "").strip()
        department = request.form.get("department", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        new_password = request.form.get("new_password", "")

        if not full_name:
            flash("Full name cannot be empty.", "danger")
            return render_template("student/profile.html")

        current_user.full_name = full_name
        current_user.contact_details = contact_details
        current_user.department = department
        current_user.roll_number = roll_number

        if new_password:
            if len(new_password) < 6:
                flash("New password must be at least 6 characters long.", "danger")
                return render_template("student/profile.html")
            current_user.set_password(new_password)

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("student.profile"))

    return render_template("student/profile.html")

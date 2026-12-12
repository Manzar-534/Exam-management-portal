import os
from datetime import date, timedelta
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import or_

from charts import generate_admin_charts
from forms_validation import EXAM_STATUSES, EXAM_TYPES, parse_date, role_required
from models import (
    Booking,
    Course,
    ExamExaminer,
    Examination,
    ExaminationRubric,
    ExaminationSlot,
    User,
    db,
)

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    courses = Course.query.all()
    exams = Examination.query.order_by(Examination.created_at.desc()).all()
    examiners = User.query.filter_by(role="examiner").all()
    students = User.query.filter_by(role="student").all()
    slots = ExaminationSlot.query.all()
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()

    pending_examiners = [e for e in examiners if e.status == "Pending"]

    charts_dir = os.path.join(current_app.root_path, "static", "charts")
    chart_files = generate_admin_charts(charts_dir, exams, slots, bookings)

    stats = {
        "total_courses": len(courses),
        "total_exams": len(exams),
        "total_examiners": len(examiners),
        "pending_examiners": len(pending_examiners),
        "total_students": len(students),
        "total_slots": len(slots),
        "total_bookings": len(bookings),
    }

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        pending_examiners=pending_examiners,
        recent_exams=exams[:5],
        recent_bookings=bookings[:6],
        chart_files=chart_files,
    )


# ---------------------------------------------------------------------------
# Course Management
# ---------------------------------------------------------------------------
@admin_bp.route("/courses")
@role_required("admin")
def courses():
    all_courses = Course.query.order_by(Course.created_at.desc()).all()
    return render_template("admin/courses.html", courses=all_courses)


@admin_bp.route("/courses/new", methods=["GET", "POST"])
@role_required("admin")
def create_course():
    if request.method == "POST":
        course_code = request.form.get("course_code", "").strip().upper()
        course_name = request.form.get("course_name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active").strip()

        if not course_code or not course_name:
            flash("Course code and course name are required.", "danger")
            return render_template(
                "admin/course_form.html", course=None, form=request.form
            )

        if Course.query.filter_by(course_code=course_code).first():
            flash("A course with this code already exists.", "danger")
            return render_template(
                "admin/course_form.html", course=None, form=request.form
            )

        course = Course(
            course_code=course_code,
            course_name=course_name,
            description=description,
            status=status if status in ("Active", "Inactive") else "Active",
        )
        db.session.add(course)
        db.session.commit()
        flash(f"Course {course_code} created successfully.", "success")
        return redirect(url_for("admin.courses"))

    return render_template("admin/course_form.html", course=None, form={})


@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    course = db.get_or_404(Course, course_id)
    if request.method == "POST":
        course_code = request.form.get("course_code", "").strip().upper()
        course_name = request.form.get("course_name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active").strip()

        if not course_code or not course_name:
            flash("Course code and course name are required.", "danger")
            return render_template(
                "admin/course_form.html", course=course, form=request.form
            )

        existing = Course.query.filter(
            Course.course_code == course_code, Course.id != course.id
        ).first()
        if existing:
            flash("Another course already uses this course code.", "danger")
            return render_template(
                "admin/course_form.html", course=course, form=request.form
            )

        course.course_code = course_code
        course.course_name = course_name
        course.description = description
        course.status = status if status in ("Active", "Inactive") else "Active"
        db.session.commit()
        flash("Course updated successfully.", "success")
        return redirect(url_for("admin.courses"))

    return render_template("admin/course_form.html", course=course, form=course)


@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@role_required("admin")
def delete_course(course_id):
    course = db.get_or_404(Course, course_id)
    db.session.delete(course)
    db.session.commit()
    flash(f"Course {course.course_code} removed.", "info")
    return redirect(url_for("admin.courses"))


# ---------------------------------------------------------------------------
# Examination Management & Timeline / Phase Controls
# ---------------------------------------------------------------------------
@admin_bp.route("/examinations")
@role_required("admin")
def examinations():
    all_exams = Examination.query.order_by(Examination.created_at.desc()).all()
    return render_template("admin/examinations.html", exams=all_exams)


@admin_bp.route("/examinations/new", methods=["GET", "POST"])
@role_required("admin")
def create_examination():
    all_courses = Course.query.filter_by(status="Active").order_by(Course.course_code).all()
    approved_examiners = (
        User.query.filter_by(role="examiner", status="Approved")
        .order_by(User.full_name)
        .all()
    )

    if request.method == "POST":
        course_id = request.form.get("course_id", type=int)
        exam_name = request.form.get("exam_name", "").strip()
        exam_type = request.form.get("exam_type", "").strip()
        duration = request.form.get("duration", type=int)
        max_marks = request.form.get("max_marks", type=float)
        sc_start = parse_date(request.form.get("slot_creation_start", ""))
        sc_end = parse_date(request.form.get("slot_creation_end", ""))
        sb_start = parse_date(request.form.get("slot_booking_start", ""))
        sb_end = parse_date(request.form.get("slot_booking_end", ""))
        status = request.form.get("status", "Draft").strip()
        instructions = request.form.get("instructions", "").strip()
        examiner_ids = request.form.getlist("examiner_ids", type=int)

        errors = []
        if not course_id or not db.session.get(Course, course_id):
            errors.append("Please select a valid course.")
        if not exam_name:
            errors.append("Examination name is required.")
        if exam_type not in EXAM_TYPES:
            errors.append("Please select a valid examination type.")
        if not duration or duration <= 0:
            errors.append("Duration must be a positive number of minutes.")
        if not max_marks or max_marks <= 0:
            errors.append("Maximum marks must be positive.")
        if not all([sc_start, sc_end, sb_start, sb_end]):
            errors.append("All timeline dates are required.")
        elif sc_start > sc_end or sb_start > sb_end:
            errors.append("Start dates cannot be after end dates.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "admin/exam_form.html",
                exam=None,
                courses=all_courses,
                examiners=approved_examiners,
                exam_types=EXAM_TYPES,
                exam_statuses=EXAM_STATUSES,
                selected_examiner_ids=examiner_ids,
                defaults=request.form,
            )

        exam = Examination(
            course_id=course_id,
            exam_name=exam_name,
            exam_type=exam_type,
            duration=duration,
            max_marks=max_marks,
            slot_creation_start=sc_start,
            slot_creation_end=sc_end,
            slot_booking_start=sb_start,
            slot_booking_end=sb_end,
            status=status if status in EXAM_STATUSES else "Draft",
            instructions=instructions,
        )
        db.session.add(exam)
        db.session.flush()

        for ex_id in set(examiner_ids):
            examiner = User.query.filter_by(id=ex_id, role="examiner").first()
            if examiner:
                db.session.add(ExamExaminer(exam_id=exam.id, examiner_id=ex_id))

        db.session.commit()
        flash(f"Examination '{exam.exam_name}' created.", "success")
        return redirect(url_for("admin.examinations"))

    today = date.today()
    defaults = {
        "slot_creation_start": today.isoformat(),
        "slot_creation_end": (today + timedelta(days=5)).isoformat(),
        "slot_booking_start": today.isoformat(),
        "slot_booking_end": (today + timedelta(days=10)).isoformat(),
        "duration": 30,
        "max_marks": 100,
    }
    return render_template(
        "admin/exam_form.html",
        exam=None,
        courses=all_courses,
        examiners=approved_examiners,
        exam_types=EXAM_TYPES,
        exam_statuses=EXAM_STATUSES,
        selected_examiner_ids=[],
        defaults=defaults,
    )


@admin_bp.route("/examinations/<int:exam_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_examination(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    all_courses = Course.query.order_by(Course.course_code).all()
    approved_examiners = (
        User.query.filter_by(role="examiner", status="Approved")
        .order_by(User.full_name)
        .all()
    )
    selected_ids = [link.examiner_id for link in exam.examiner_links]

    if request.method == "POST":
        course_id = request.form.get("course_id", type=int)
        exam_name = request.form.get("exam_name", "").strip()
        exam_type = request.form.get("exam_type", "").strip()
        duration = request.form.get("duration", type=int)
        max_marks = request.form.get("max_marks", type=float)
        sc_start = parse_date(request.form.get("slot_creation_start", ""))
        sc_end = parse_date(request.form.get("slot_creation_end", ""))
        sb_start = parse_date(request.form.get("slot_booking_start", ""))
        sb_end = parse_date(request.form.get("slot_booking_end", ""))
        status = request.form.get("status", exam.status).strip()
        instructions = request.form.get("instructions", "").strip()
        examiner_ids = request.form.getlist("examiner_ids", type=int)

        if (
            not course_id
            or not exam_name
            or exam_type not in EXAM_TYPES
            or not duration
            or duration <= 0
            or not max_marks
            or max_marks <= 0
            or not all([sc_start, sc_end, sb_start, sb_end])
            or sc_start > sc_end
            or sb_start > sb_end
        ):
            flash("Please provide valid examination details and timeline dates.", "danger")
            return render_template(
                "admin/exam_form.html",
                exam=exam,
                courses=all_courses,
                examiners=approved_examiners,
                exam_types=EXAM_TYPES,
                exam_statuses=EXAM_STATUSES,
                selected_examiner_ids=examiner_ids,
                defaults=request.form,
            )

        exam.course_id = course_id
        exam.exam_name = exam_name
        exam.exam_type = exam_type
        exam.duration = duration
        exam.max_marks = max_marks
        exam.slot_creation_start = sc_start
        exam.slot_creation_end = sc_end
        exam.slot_booking_start = sb_start
        exam.slot_booking_end = sb_end
        if status in EXAM_STATUSES:
            exam.status = status
        exam.instructions = instructions

        # Update assigned examiners
        ExamExaminer.query.filter_by(exam_id=exam.id).delete()
        for ex_id in set(examiner_ids):
            examiner = User.query.filter_by(id=ex_id, role="examiner").first()
            if examiner:
                db.session.add(ExamExaminer(exam_id=exam.id, examiner_id=ex_id))

        db.session.commit()
        flash("Examination updated successfully.", "success")
        return redirect(url_for("admin.examinations"))

    return render_template(
        "admin/exam_form.html",
        exam=exam,
        courses=all_courses,
        examiners=approved_examiners,
        exam_types=EXAM_TYPES,
        exam_statuses=EXAM_STATUSES,
        selected_examiner_ids=selected_ids,
        defaults={},
    )


@admin_bp.route("/examinations/<int:exam_id>/status", methods=["POST"])
@role_required("admin")
def update_exam_status(exam_id):
    """Open/close examiner slot creation, open/close student booking, or mark completed."""
    exam = db.get_or_404(Examination, exam_id)
    new_status = request.form.get("status", "").strip()
    if new_status not in EXAM_STATUSES:
        flash("Invalid examination status.", "danger")
        return redirect(url_for("admin.examinations"))

    today = date.today()
    # Keep timeline dates aligned if Admin explicitly opens a phase today
    if new_status == "Slot Creation":
        if today < exam.slot_creation_start:
            exam.slot_creation_start = today
        if today > exam.slot_creation_end:
            exam.slot_creation_end = today + timedelta(days=5)
    elif new_status == "Booking Open":
        if today < exam.slot_booking_start:
            exam.slot_booking_start = today
        if today > exam.slot_booking_end:
            exam.slot_booking_end = today + timedelta(days=5)

    exam.status = new_status
    db.session.commit()
    flash(f"'{exam.exam_name}' status updated to '{new_status}'.", "success")
    return redirect(url_for("admin.examinations"))


@admin_bp.route("/examinations/<int:exam_id>/publish", methods=["POST"])
@role_required("admin")
def toggle_publish_results(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    exam.results_published = not exam.results_published
    db.session.commit()
    state = "published" if exam.results_published else "unpublished"
    flash(f"Results for '{exam.exam_name}' are now {state}.", "info")
    return redirect(url_for("admin.examinations"))


@admin_bp.route("/examinations/<int:exam_id>/delete", methods=["POST"])
@role_required("admin")
def delete_examination(exam_id):
    exam = db.get_or_404(Examination, exam_id)
    db.session.delete(exam)
    db.session.commit()
    flash(f"Examination '{exam.exam_name}' deleted.", "info")
    return redirect(url_for("admin.examinations"))


# ---------------------------------------------------------------------------
# Examination Rubrics
# ---------------------------------------------------------------------------
@admin_bp.route("/examinations/<int:exam_id>/rubrics", methods=["GET", "POST"])
@role_required("admin")
def manage_rubrics(exam_id):
    exam = db.get_or_404(Examination, exam_id)

    if request.method == "POST":
        criterion_name = request.form.get("criterion_name", "").strip()
        max_marks = request.form.get("max_marks", type=float)
        weightage = request.form.get("weightage", type=float) or 0.0
        description = request.form.get("description", "").strip()

        if not criterion_name or not max_marks or max_marks <= 0:
            flash("Criterion name and positive maximum marks are required.", "danger")
        else:
            rubric = ExaminationRubric(
                exam_id=exam.id,
                criterion_name=criterion_name,
                max_marks=max_marks,
                weightage=weightage,
                description=description,
            )
            db.session.add(rubric)
            db.session.commit()
            flash(f"Rubric criterion '{criterion_name}' added.", "success")
        return redirect(url_for("admin.manage_rubrics", exam_id=exam.id))

    total_rubric_marks = sum(r.max_marks for r in exam.rubrics)
    total_weightage = sum(r.weightage for r in exam.rubrics)
    return render_template(
        "admin/rubrics.html",
        exam=exam,
        total_rubric_marks=total_rubric_marks,
        total_weightage=total_weightage,
    )


@admin_bp.route("/rubrics/<int:rubric_id>/delete", methods=["POST"])
@role_required("admin")
def delete_rubric(rubric_id):
    rubric = db.get_or_404(ExaminationRubric, rubric_id)
    exam_id = rubric.exam_id
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric criterion removed.", "info")
    return redirect(url_for("admin.manage_rubrics", exam_id=exam_id))


# ---------------------------------------------------------------------------
# Examiner Management (Add, Approve, Deactivate)
# ---------------------------------------------------------------------------
@admin_bp.route("/examiners", methods=["GET", "POST"])
@role_required("admin")
def examiners():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        contact_details = request.form.get("contact_details", "").strip()
        department = request.form.get("department", "").strip()

        if not full_name or not email or len(password) < 6:
            flash(
                "Full name, valid email, and password (min 6 chars) are required.",
                "danger",
            )
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            examiner = User(
                full_name=full_name,
                email=email,
                role="examiner",
                contact_details=contact_details,
                department=department,
                status="Approved",
            )
            examiner.set_password(password)
            db.session.add(examiner)
            db.session.commit()
            flash(f"Examiner '{full_name}' added and approved.", "success")
        return redirect(url_for("admin.examiners"))

    all_examiners = (
        User.query.filter_by(role="examiner").order_by(User.created_at.desc()).all()
    )
    return render_template("admin/examiners.html", examiners=all_examiners)


@admin_bp.route("/examiners/<int:user_id>/status", methods=["POST"])
@role_required("admin")
def update_examiner_status(user_id):
    examiner = User.query.filter_by(id=user_id, role="examiner").first_or_404()
    new_status = request.form.get("status", "").strip()
    if new_status not in ("Approved", "Pending", "Deactivated"):
        flash("Invalid status value.", "danger")
        return redirect(url_for("admin.examiners"))

    examiner.status = new_status
    db.session.commit()
    flash(f"Examiner '{examiner.full_name}' status changed to {new_status}.", "success")
    return redirect(url_for("admin.examiners"))


# ---------------------------------------------------------------------------
# All Slots & Reassign Examiner
# ---------------------------------------------------------------------------
@admin_bp.route("/slots")
@role_required("admin")
def slots():
    exam_id = request.args.get("exam_id", type=int)
    query = ExaminationSlot.query
    if exam_id:
        query = query.filter_by(exam_id=exam_id)
    all_slots = query.order_by(
        ExaminationSlot.date.desc(), ExaminationSlot.start_time.asc()
    ).all()
    all_exams = Examination.query.order_by(Examination.exam_name).all()
    approved_examiners = (
        User.query.filter_by(role="examiner", status="Approved")
        .order_by(User.full_name)
        .all()
    )
    return render_template(
        "admin/slots.html",
        slots=all_slots,
        exams=all_exams,
        examiners=approved_examiners,
        selected_exam_id=exam_id,
    )


@admin_bp.route("/slots/<int:slot_id>/reassign", methods=["POST"])
@role_required("admin")
def reassign_slot_examiner(slot_id):
    """Change assigned examiner on a slot in exceptional situations."""
    slot = db.get_or_404(ExaminationSlot, slot_id)
    new_examiner_id = request.form.get("examiner_id", type=int)
    new_examiner = User.query.filter_by(
        id=new_examiner_id, role="examiner", status="Approved"
    ).first()
    if not new_examiner:
        flash("Please select a valid approved examiner.", "danger")
        return redirect(url_for("admin.slots"))

    slot.examiner_id = new_examiner.id
    # Ensure the reassigned examiner is also linked to the examination
    link = ExamExaminer.query.filter_by(
        exam_id=slot.exam_id, examiner_id=new_examiner.id
    ).first()
    if not link:
        db.session.add(ExamExaminer(exam_id=slot.exam_id, examiner_id=new_examiner.id))

    db.session.commit()
    flash(
        f"Slot #{slot.id} reassigned to {new_examiner.full_name}.",
        "success",
    )
    return redirect(url_for("admin.slots"))


# ---------------------------------------------------------------------------
# All Bookings & Reschedule Booking
# ---------------------------------------------------------------------------
@admin_bp.route("/bookings")
@role_required("admin")
def bookings():
    status_filter = request.args.get("status", "").strip()
    query = Booking.query
    if status_filter in ("Booked", "Cancelled", "Completed"):
        query = query.filter_by(status=status_filter)
    all_bookings = query.order_by(Booking.booking_date.desc()).all()

    # Map exam_id -> available slots for rescheduling dropdown
    available_slots_by_exam = {}
    for slot in ExaminationSlot.query.filter(
        ExaminationSlot.status == "Available", ExaminationSlot.available_seats > 0
    ).order_by(ExaminationSlot.date.asc(), ExaminationSlot.start_time.asc()).all():
        available_slots_by_exam.setdefault(slot.exam_id, []).append(slot)

    return render_template(
        "admin/bookings.html",
        bookings=all_bookings,
        status_filter=status_filter,
        available_slots_by_exam=available_slots_by_exam,
    )


@admin_bp.route("/bookings/<int:booking_id>/reschedule", methods=["POST"])
@role_required("admin")
def reschedule_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    new_slot_id = request.form.get("new_slot_id", type=int)

    if booking.status != "Booked":
        flash("Only active 'Booked' records can be rescheduled.", "warning")
        return redirect(url_for("admin.bookings"))

    new_slot = db.session.get(ExaminationSlot, new_slot_id)
    if not new_slot or new_slot.exam_id != booking.exam_id:
        flash("Please select a valid slot belonging to the same examination.", "danger")
        return redirect(url_for("admin.bookings"))

    if new_slot.id == booking.slot_id:
        flash("The booking is already assigned to that slot.", "info")
        return redirect(url_for("admin.bookings"))

    if new_slot.status != "Available" or new_slot.available_seats <= 0:
        flash("Selected target slot has no available seats.", "danger")
        return redirect(url_for("admin.bookings"))

    old_slot = booking.slot
    booking.slot_id = new_slot.id
    db.session.flush()

    old_slot.sync_availability()
    new_slot.sync_availability()
    db.session.commit()

    flash(
        f"Booking #{booking.id} rescheduled to Slot #{new_slot.id} "
        f"({new_slot.date} {new_slot.start_time.strftime('%H:%M')}).",
        "success",
    )
    return redirect(url_for("admin.bookings"))


# ---------------------------------------------------------------------------
# Unified Search (Students, Examiners, Examinations, Bookings by Name or ID)
# ---------------------------------------------------------------------------
@admin_bp.route("/search")
@role_required("admin")
def search():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "all").strip()

    students = []
    examiners = []
    exams = []
    bookings_list = []

    if q:
        numeric_id = int(q) if q.isdigit() else None
        like_q = f"%{q}%"

        if category in ("all", "students"):
            conds = [
                User.full_name.ilike(like_q),
                User.email.ilike(like_q),
                User.roll_number.ilike(like_q),
            ]
            if numeric_id is not None:
                conds.append(User.id == numeric_id)
            students = User.query.filter(User.role == "student", or_(*conds)).all()

        if category in ("all", "examiners"):
            conds = [
                User.full_name.ilike(like_q),
                User.email.ilike(like_q),
                User.department.ilike(like_q),
            ]
            if numeric_id is not None:
                conds.append(User.id == numeric_id)
            examiners = User.query.filter(User.role == "examiner", or_(*conds)).all()

        if category in ("all", "examinations"):
            conds = [
                Examination.exam_name.ilike(like_q),
                Examination.exam_type.ilike(like_q),
            ]
            if numeric_id is not None:
                conds.append(Examination.id == numeric_id)
            exams = Examination.query.filter(or_(*conds)).all()

        if category in ("all", "bookings"):
            query = Booking.query.join(User, Booking.student_id == User.id).join(
                Examination, Booking.exam_id == Examination.id
            )
            conds = [
                User.full_name.ilike(like_q),
                Examination.exam_name.ilike(like_q),
            ]
            if numeric_id is not None:
                conds.append(Booking.id == numeric_id)
            bookings_list = query.filter(or_(*conds)).all()

    return render_template(
        "admin/search.html",
        q=q,
        category=category,
        students=students,
        examiners=examiners,
        exams=exams,
        bookings=bookings_list,
    )

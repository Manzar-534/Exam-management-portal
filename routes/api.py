from flask import Blueprint, jsonify, request
from models import Booking, Course, Examination, ExaminationSlot, User, db

api_bp = Blueprint("api", __name__)


@api_bp.route("/courses", methods=["GET"])
def api_courses():
    courses = Course.query.order_by(Course.course_code).all()
    return jsonify({"courses": [c.to_dict() for c in courses]}), 200


@api_bp.route("/examinations", methods=["GET"])
def api_examinations():
    status = request.args.get("status")
    query = Examination.query
    if status:
        query = query.filter_by(status=status)
    exams = query.order_by(Examination.id.desc()).all()
    return jsonify({"examinations": [e.to_dict() for e in exams]}), 200


@api_bp.route("/examinations/<int:exam_id>", methods=["GET"])
def api_examination_detail(exam_id):
    exam = db.session.get(Examination, exam_id)
    if not exam:
        return jsonify({"error": "Examination not found"}), 404
    data = exam.to_dict()
    data["rubrics"] = [r.to_dict() for r in exam.rubrics]
    data["slots"] = [s.to_dict() for s in exam.slots]
    return jsonify(data), 200


@api_bp.route("/examiners", methods=["GET"])
def api_examiners():
    examiners = User.query.filter_by(role="examiner").all()
    return jsonify({"examiners": [e.to_dict() for e in examiners]}), 200


@api_bp.route("/students", methods=["GET"])
def api_students():
    students = User.query.filter_by(role="student").all()
    return jsonify({"students": [s.to_dict() for s in students]}), 200


@api_bp.route("/slots", methods=["GET"])
def api_slots():
    exam_id = request.args.get("exam_id", type=int)
    query = ExaminationSlot.query
    if exam_id:
        query = query.filter_by(exam_id=exam_id)
    slots = query.order_by(ExaminationSlot.date.asc()).all()
    return jsonify({"slots": [s.to_dict() for s in slots]}), 200


@api_bp.route("/bookings", methods=["GET"])
def api_bookings():
    student_id = request.args.get("student_id", type=int)
    query = Booking.query
    if student_id:
        query = query.filter_by(student_id=student_id)
    bookings = query.order_by(Booking.booking_date.desc()).all()
    return jsonify({"bookings": [b.to_dict() for b in bookings]}), 200

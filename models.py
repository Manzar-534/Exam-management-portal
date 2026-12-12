from datetime import datetime
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    """Stores Admin, Examiner, and Student accounts."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # admin | examiner | student
    contact_details = db.Column(db.String(120), default="")
    department = db.Column(db.String(120), default="")
    roll_number = db.Column(db.String(50), default="")
    # Approved | Pending | Deactivated
    status = db.Column(db.String(20), nullable=False, default="Approved")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    assigned_exam_links = db.relationship(
        "ExamExaminer", back_populates="examiner", cascade="all, delete-orphan"
    )
    slots = db.relationship(
        "ExaminationSlot",
        foreign_keys="ExaminationSlot.examiner_id",
        back_populates="examiner",
    )
    bookings = db.relationship(
        "Booking",
        foreign_keys="Booking.student_id",
        back_populates="student",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_active_account(self) -> bool:
        return self.status == "Approved"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "contact_details": self.contact_details,
            "department": self.department,
            "roll_number": self.roll_number,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Course(db.Model):
    """Academic course under which examinations are conducted."""

    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    course_name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(20), nullable=False, default="Active")  # Active | Inactive
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    examinations = db.relationship(
        "Examination", back_populates="course", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "course_code": self.course_code,
            "course_name": self.course_name,
            "description": self.description,
            "status": self.status,
            "examination_count": len(self.examinations),
        }


class Examination(db.Model):
    """Examination created by Admin under a specific Course."""

    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id"), nullable=False)
    exam_name = db.Column(db.String(150), nullable=False)
    # Viva | Practical | Project Demo | Assessment
    exam_type = db.Column(db.String(40), nullable=False)
    duration = db.Column(db.Integer, nullable=False)  # in minutes
    max_marks = db.Column(db.Float, nullable=False)
    slot_creation_start = db.Column(db.Date, nullable=False)
    slot_creation_end = db.Column(db.Date, nullable=False)
    slot_booking_start = db.Column(db.Date, nullable=False)
    slot_booking_end = db.Column(db.Date, nullable=False)
    # Draft | Slot Creation | Booking Open | Closed | Completed
    status = db.Column(db.String(30), nullable=False, default="Draft")
    results_published = db.Column(db.Boolean, nullable=False, default=False)
    instructions = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    course = db.relationship("Course", back_populates="examinations")
    rubrics = db.relationship(
        "ExaminationRubric", back_populates="examination", cascade="all, delete-orphan"
    )
    slots = db.relationship(
        "ExaminationSlot", back_populates="examination", cascade="all, delete-orphan"
    )
    examiner_links = db.relationship(
        "ExamExaminer", back_populates="examination", cascade="all, delete-orphan"
    )
    bookings = db.relationship(
        "Booking", back_populates="examination", cascade="all, delete-orphan"
    )

    @property
    def assigned_examiners(self):
        return [link.examiner for link in self.examiner_links]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "course_id": self.course_id,
            "course_code": self.course.course_code if self.course else None,
            "course_name": self.course.course_name if self.course else None,
            "exam_name": self.exam_name,
            "exam_type": self.exam_type,
            "duration": self.duration,
            "max_marks": self.max_marks,
            "slot_creation_start": self.slot_creation_start.isoformat(),
            "slot_creation_end": self.slot_creation_end.isoformat(),
            "slot_booking_start": self.slot_booking_start.isoformat(),
            "slot_booking_end": self.slot_booking_end.isoformat(),
            "status": self.status,
            "results_published": self.results_published,
            "slot_count": len(self.slots),
            "booking_count": len(self.bookings),
        }


class ExamExaminer(db.Model):

    __tablename__ = "exam_examiners"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "examiner_id", name="uq_exam_examiner"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)

    examination = db.relationship("Examination", back_populates="examiner_links")
    examiner = db.relationship("User", back_populates="assigned_exam_links")


class ExaminationRubric(db.Model):


    __tablename__ = "examination_rubrics"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    criterion_name = db.Column(db.String(120), nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float, nullable=False, default=0.0)
    description = db.Column(db.Text, default="")

    examination = db.relationship("Examination", back_populates="rubrics")
    scores = db.relationship(
        "EvaluationScore", back_populates="rubric", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "exam_id": self.exam_id,
            "criterion_name": self.criterion_name,
            "max_marks": self.max_marks,
            "weightage": self.weightage,
            "description": self.description,
        }


class ExaminationSlot(db.Model):


    __tablename__ = "examination_slots"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    max_capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    # Available | Full | Cancelled | Completed
    status = db.Column(db.String(20), nullable=False, default="Available")
    venue = db.Column(db.String(150), default="Online / Assigned Room")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    examination = db.relationship("Examination", back_populates="slots")
    examiner = db.relationship(
        "User", foreign_keys=[examiner_id], back_populates="slots"
    )
    bookings = db.relationship(
        "Booking", back_populates="slot", cascade="all, delete-orphan"
    )

    def sync_availability(self) -> None:
        """Recompute available seats and auto-toggle Available/Full status."""
        active_count = sum(
            1 for b in self.bookings if b.status in ("Booked", "Completed")
        )
        self.available_seats = max(0, self.max_capacity - active_count)
        if self.status not in ("Cancelled", "Completed"):
            self.status = "Full" if self.available_seats == 0 else "Available"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "exam_id": self.exam_id,
            "exam_name": self.examination.exam_name if self.examination else None,
            "examiner_id": self.examiner_id,
            "examiner_name": self.examiner.full_name if self.examiner else None,
            "date": self.date.isoformat(),
            "start_time": self.start_time.strftime("%H:%M"),
            "end_time": self.end_time.strftime("%H:%M"),
            "max_capacity": self.max_capacity,
            "available_seats": self.available_seats,
            "status": self.status,
            "venue": self.venue,
        }


class Booking(db.Model):

    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    slot_id = db.Column(
        db.Integer, db.ForeignKey("examination_slots.id"), nullable=False
    )
    exam_id = db.Column(db.Integer, db.ForeignKey("examinations.id"), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    # Booked | Cancelled | Completed
    status = db.Column(db.String(20), nullable=False, default="Booked")
    total_marks = db.Column(db.Float, nullable=True)
    remarks = db.Column(db.Text, default="")
    evaluated_at = db.Column(db.DateTime, nullable=True)

    student = db.relationship(
        "User", foreign_keys=[student_id], back_populates="bookings"
    )
    slot = db.relationship("ExaminationSlot", back_populates="bookings")
    examination = db.relationship("Examination", back_populates="bookings")
    evaluation_scores = db.relationship(
        "EvaluationScore", back_populates="booking", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student.full_name if self.student else None,
            "slot_id": self.slot_id,
            "exam_id": self.exam_id,
            "exam_name": self.examination.exam_name if self.examination else None,
            "booking_date": self.booking_date.isoformat() if self.booking_date else None,
            "status": self.status,
            "total_marks": self.total_marks,
            "remarks": self.remarks,
            "evaluated_at": self.evaluated_at.isoformat() if self.evaluated_at else None,
        }


class EvaluationScore(db.Model):


    __tablename__ = "evaluation_scores"
    __table_args__ = (
        db.UniqueConstraint("booking_id", "rubric_id", name="uq_booking_rubric"),
    )

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=False)
    rubric_id = db.Column(
        db.Integer, db.ForeignKey("examination_rubrics.id"), nullable=False
    )
    marks_awarded = db.Column(db.Float, nullable=False, default=0.0)
    comment = db.Column(db.String(255), default="")

    booking = db.relationship("Booking", back_populates="evaluation_scores")
    rubric = db.relationship("ExaminationRubric", back_populates="scores")

"""
Optional helper script to populate sample courses, examinations, rubrics,
examiners, students, slots, and bookings for quick local demos.

Run with:
    python seed_demo.py
"""

from datetime import date, time, timedelta
from app import create_app
from models import (
    Booking,
    Course,
    EvaluationScore,
    ExamExaminer,
    Examination,
    ExaminationRubric,
    ExaminationSlot,
    User,
    db,
)


def seed_demo_data():
    app = create_app()
    with app.app_context():
        if Course.query.first():
            print("Demo data already exists. Skipping seed.")
            return

        # 1. Examiners (one approved, one pending)
        ex1 = User(
            full_name="Dr. Aliya Khan",
            email="aliya@emp.edu",
            role="examiner",
            contact_details="+91-9876543210",
            department="Computer Science",
            status="Approved",
        )
        ex1.set_password("examiner123")

        ex2 = User(
            full_name="Prof. Vikram Solanki",
            email="vikran@emp.edu",
            role="examiner",
            contact_details="+91-9876543211",
            department="Data Science",
            status="Pending",
        )
        ex2.set_password("examiner123")

        # 2. Students
        st1 = User(
            full_name="Riya Sharma",
            email="riya@student.edu",
            role="student",
            contact_details="+91-9123456780",
            department="BS Data Science",
            roll_number="23F2001045",
            status="Approved",
        )
        st1.set_password("student123")

        st2 = User(
            full_name="Anuj Yadav",
            email="anuj@student.edu",
            role="student",
            contact_details="+91-9123456781",
            department="BS Data Science",
            roll_number="23F2001089",
            status="Approved",
        )
        st2.set_password("student123")

        db.session.add_all([ex1, ex2, st1, st2])
        db.session.flush()

        # 3. Courses
        c1 = Course(
            course_code="CS2003",
            course_name="Modern Application Development I",
            description="Web application development with Flask, SQLite, HTML, and Bootstrap.",
            status="Active",
        )
        c2 = Course(
            course_code="DS2004",
            course_name="Database Management Systems",
            description="Relational schema design, SQL, normalization, and transactions.",
            status="Active",
        )
        db.session.add_all([c1, c2])
        db.session.flush()

        today = date.today()

        # 4. Examinations
        exam1 = Examination(
            course_id=c1.id,
            exam_name="MAD-1 Project Viva",
            exam_type="Project Demo",
            duration=30,
            max_marks=100,
            slot_creation_start=today - timedelta(days=7),
            slot_creation_end=today + timedelta(days=2),
            slot_booking_start=today - timedelta(days=5),
            slot_booking_end=today + timedelta(days=7),
            status="Booking Open",
            results_published=True,
            instructions="Demonstrate your live Flask app and explain your database models.",
        )
        exam2 = Examination(
            course_id=c2.id,
            exam_name="SQL Practical Assessment",
            exam_type="Practical",
            duration=45,
            max_marks=50,
            slot_creation_start=today - timedelta(days=1),
            slot_creation_end=today + timedelta(days=5),
            slot_booking_start=today + timedelta(days=6),
            slot_booking_end=today + timedelta(days=12),
            status="Slot Creation",
            results_published=False,
            instructions="Hands-on SQL querying and schema normalization.",
        )
        db.session.add_all([exam1, exam2])
        db.session.flush()

        # Assign approved examiner to both exams
        db.session.add_all(
            [
                ExamExaminer(exam_id=exam1.id, examiner_id=ex1.id),
                ExamExaminer(exam_id=exam2.id, examiner_id=ex1.id),
            ]
        )

        # 5. Rubrics for exam1
        r1 = ExaminationRubric(
            exam_id=exam1.id,
            criterion_name="Core Functionality & Database",
            max_marks=40,
            weightage=40,
            description="All mandatory features working with programmatic SQLite schema.",
        )
        r2 = ExaminationRubric(
            exam_id=exam1.id,
            criterion_name="Code Quality & Architecture",
            max_marks=30,
            weightage=30,
            description="Modular Flask blueprints, validation, and clean Jinja2 templates.",
        )
        r3 = ExaminationRubric(
            exam_id=exam1.id,
            criterion_name="Viva & Live Demo",
            max_marks=30,
            weightage=30,
            description="Clear explanation and ability to make live modifications.",
        )
        db.session.add_all([r1, r2, r3])
        db.session.flush()

        # 6. Slots
        slot1 = ExaminationSlot(
            exam_id=exam1.id,
            examiner_id=ex1.id,
            date=today + timedelta(days=3),
            start_time=time(10, 0),
            end_time=time(10, 30),
            max_capacity=2,
            available_seats=1,
            status="Available",
            venue="Lab 204 / Meet Room A",
        )
        slot2 = ExaminationSlot(
            exam_id=exam1.id,
            examiner_id=ex1.id,
            date=today - timedelta(days=3),
            start_time=time(11, 0),
            end_time=time(11, 30),
            max_capacity=1,
            available_seats=0,
            status="Full",
            venue="Lab 204 / Meet Room A",
        )
        db.session.add_all([slot1, slot2])
        db.session.flush()

        # 7. Bookings (one booked, one completed with rubric evaluation)
        b1 = Booking(
            student_id=st1.id,
            slot_id=slot1.id,
            exam_id=exam1.id,
            status="Booked",
        )
        b2 = Booking(
            student_id=st2.id,
            slot_id=slot2.id,
            exam_id=exam1.id,
            status="Completed",
            total_marks=88.0,
            remarks="Strong schema design and clean role-based access control.",
        )
        db.session.add_all([b1, b2])
        db.session.flush()

        db.session.add_all(
            [
                EvaluationScore(
                    booking_id=b2.id,
                    rubric_id=r1.id,
                    marks_awarded=36,
                    comment="All core workflows verified.",
                ),
                EvaluationScore(
                    booking_id=b2.id,
                    rubric_id=r2.id,
                    marks_awarded=26,
                    comment="Clean blueprint separation.",
                ),
                EvaluationScore(
                    booking_id=b2.id,
                    rubric_id=r3.id,
                    marks_awarded=26,
                    comment="Confident explanation.",
                ),
            ]
        )

        db.session.commit()
        print("Demo data seeded successfully.")
        print("Admin:    admin@emp.edu / admin123")
        print("Examiner: aliya@emp.edu / examiner123 (Approved)")
        print("Examiner: vikram@emp.edu / examiner123 (Pending Approval)")
        print("Student:  riya@student.edu / student123")
        print("Student:  anuj@student.edu / student123")


if __name__ == "__main__":
    seed_demo_data()

# Examination Management Portal (EMP)

A role-based Examination Management Portal built with **Flask**, **Jinja2**, **HTML5/CSS3**, **Bootstrap 5**, and **SQLite** (with programmatic database creation and zero JavaScript for core requirements).

## Quick Start (Local Demo)

1. **Create a virtual environment & install dependencies:**
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate

   pip install -r requirements.txt
   ```

2. **(Optional) Seed sample demo data:**
   ```bash
   python seed_demo.py
   ```

3. **Run the application:**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.
   The SQLite database (`instance/emp.db`) and the pre-existing Admin account are created programmatically on first run.

## Default Credentials

| Role | Email | Password | Notes |
| --- | --- | --- | --- |
| **Admin** (auto-created) | `admin@emp.edu` | `admin123` | Pre-existing superuser; no Admin self-registration |
| **Examiner** (from `seed_demo.py`) | `aliya@emp.edu` | `examiner123` | Approved examiner |
| **Examiner** (from `seed_demo.py`) | `ahmad@emp.edu` | `examiner123` | Pending Admin approval |
| **Student** (from `seed_demo.py`) | `muskan@student.edu` | `student123` | Active student |
| **Student** (from `seed_demo.py`) | `abaan@student.edu` | `student123` | Active student |

## Database Schema (Programmatic SQLite via SQLAlchemy)

- **`users`**: Unified table for Admin, Examiners, and Students (`id`, `full_name`, `email`, `password_hash`, `role`, `contact_details`, `department`, `roll_number`, `status`, `created_at`).
- **`courses`**: Course catalog (`id`, `course_code`, `course_name`, `description`, `status`).
- **`examinations`**: Examinations under a course (`id`, `course_id`, `exam_name`, `exam_type`, `duration`, `max_marks`, `slot_creation_start/end`, `slot_booking_start/end`, `status`, `results_published`).
- **`exam_examiners`**: Many-to-many assignment of Examiners to Examinations.
- **`examination_rubrics`**: Evaluation criteria (`id`, `exam_id`, `criterion_name`, `max_marks`, `weightage`, `description`).
- **`examination_slots`**: Examiner time slots (`id`, `exam_id`, `examiner_id`, `date`, `start_time`, `end_time`, `max_capacity`, `available_seats`, `status`, `venue`).
- **`bookings`**: Student slot bookings & final evaluation (`id`, `student_id`, `slot_id`, `exam_id`, `booking_date`, `status`, `total_marks`, `remarks`, `evaluated_at`).
- **`evaluation_scores`**: Rubric-wise marks awarded per booking.

## JSON API Endpoints

- `GET /api/courses` — List all courses
- `GET /api/examinations` — List examinations (supports `?status=Booking Open`)
- `GET /api/examinations/<exam_id>` — Detailed exam with rubrics and slots
- `GET /api/examiners` — List examiners
- `GET /api/students` — List students
- `GET /api/slots` — List slots (supports `?exam_id=<id>`)
- `GET /api/bookings` — List bookings (supports `?student_id=<id>`)

## Folder Structure

```
examination_management_portal/
├── app.py
├── config.py
├── models.py
├── forms_validation.py
├── charts.py
├── seed_demo.py
├── requirements.txt
├── routes/
│   ├── auth.py
│   ├── admin.py
│   ├── examiner.py
│   ├── student.py
│   └── api.py
├── templates/
├── static/
│   └── css/
│       └── style.css
├── api.yaml
├── Project_Report.pdf
└── README.md
```

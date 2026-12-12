from datetime import date, datetime
from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user


EXAM_TYPES = ["Viva", "Practical", "Project Demo", "Assessment"]
EXAM_STATUSES = ["Draft", "Slot Creation", "Booking Open", "Closed", "Completed"]


def role_required(*roles):
    """Decorator enforcing role-based access control and approval status."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please log in to access this page.", "warning")
                return redirect(url_for("auth.login"))
            if current_user.role not in roles:
                abort(403)
            if current_user.status != "Approved":
                flash(
                    "Your account is not active or is awaiting Admin approval.",
                    "warning",
                )
                return redirect(url_for("auth.login"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def parse_date(value: str):
    """Parse YYYY-MM-DD HTML date input safely."""
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_time(value: str):
    """Parse HH:MM HTML time input safely."""
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%H:%M").time()
    except ValueError:
        return None


def is_slot_creation_open(exam) -> tuple[bool, str]:
    """Check whether examiners can currently create slots for an examination."""
    if exam.status != "Slot Creation":
        return (
            False,
            f"Slot creation is closed (current exam status: {exam.status}).",
        )
    today = date.today()
    if today < exam.slot_creation_start or today > exam.slot_creation_end:
        return (
            False,
            f"Today ({today.isoformat()}) is outside the slot creation window "
            f"({exam.slot_creation_start.isoformat()} to {exam.slot_creation_end.isoformat()}).",
        )
    return True, ""


def is_booking_open(exam) -> tuple[bool, str]:
    """Check whether students can currently book or cancel slots for an examination."""
    if exam.status != "Booking Open":
        return (
            False,
            f"Slot booking is currently closed (exam status: {exam.status}).",
        )
    today = date.today()
    if today < exam.slot_booking_start or today > exam.slot_booking_end:
        return (
            False,
            f"Today ({today.isoformat()}) is outside the booking window "
            f"({exam.slot_booking_start.isoformat()} to {exam.slot_booking_end.isoformat()}).",
        )
    return True, ""


def can_modify_slot(slot) -> tuple[bool, str]:
    """Examiners can update or remove slots only before booking starts and with no active bookings."""
    if slot.examination.status not in ("Draft", "Slot Creation"):
        return (
            False,
            "Slots cannot be modified or removed once student booking has started.",
        )
    active_bookings = [b for b in slot.bookings if b.status in ("Booked", "Completed")]
    if active_bookings:
        return (
            False,
            "This slot already has booked students and cannot be modified or deleted.",
        )
    return True, ""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import User, db

auth_bp = Blueprint("auth", __name__)


def _redirect_by_role(user: User):
    if user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    if user.role == "examiner":
        return redirect(url_for("examiner.dashboard"))
    return redirect(url_for("student.dashboard"))


@auth_bp.route("/")
def index():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email)

        if user.status == "Pending":
            flash(
                "Your examiner account is awaiting Admin approval before you can log in.",
                "warning",
            )
            return render_template("auth/login.html", email=email)

        if user.status == "Deactivated":
            flash(
                "Your account has been deactivated by the Administrator.",
                "danger",
            )
            return render_template("auth/login.html", email=email)

        login_user(user)
        flash(f"Welcome back, {user.full_name}!", "success")
        return _redirect_by_role(user)

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "").strip().lower()
        contact_details = request.form.get("contact_details", "").strip()
        department = request.form.get("department", "").strip()
        roll_number = request.form.get("roll_number", "").strip()

        # Admin registration is strictly disallowed
        if role not in ("student", "examiner"):
            flash("Please choose either Student or Examiner role.", "danger")
            return render_template("auth/register.html", form=request.form)

        if not full_name or not email or not password:
            flash("Full name, email, and password are required.", "danger")
            return render_template("auth/register.html", form=request.form)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("auth/register.html", form=request.form)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html", form=request.form)

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
            return render_template("auth/register.html", form=request.form)

        # Examiners require Admin approval; Students are active immediately
        initial_status = "Pending" if role == "examiner" else "Approved"

        user = User(
            full_name=full_name,
            email=email,
            role=role,
            contact_details=contact_details,
            department=department,
            roll_number=roll_number if role == "student" else "",
            status=initial_status,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        if role == "examiner":
            flash(
                "Registration submitted! An Administrator must approve your account before you can access the Examiner dashboard.",
                "info",
            )
        else:
            flash("Registration successful! You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form={})


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))

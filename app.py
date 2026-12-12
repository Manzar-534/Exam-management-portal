from flask import Flask, render_template
from flask_login import LoginManager

from config import Config
from models import User, db


login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def init_database(app: Flask) -> None:
    """Programmatically create SQLite tables and seed the pre-existing Admin."""
    with app.app_context():
        db.create_all()
        admin = User.query.filter_by(role="admin").first()
        if not admin:
            admin = User(
                full_name="System Administrator",
                email="admin@emp.edu",
                role="admin",
                contact_details="+91-9000000000",
                department="Examination Cell",
                status="Approved",
            )
            admin.set_password("admin123")
            db.session.add(admin)
            db.session.commit()


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    # Register blueprints
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.examiner import examiner_bp
    from routes.student import student_bp
    from routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(examiner_bp, url_prefix="/examiner")
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.errorhandler(403)
    def forbidden(_e):
        return (
            render_template(
                "error.html",
                code=403,
                title="Access Denied",
                message="you don't have permission to view this page.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(_e):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not found",
                message="The requested page could not be found.",
            ),
            404,
        )

    init_database(app)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)

import os
from pathlib import Path
from sqlalchemy import inspect, text

from flask import Flask, send_from_directory

from config import Config
from app.extensions import db, login_manager, csrf, limiter
from app.models import *


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Create folders needed by the database and uploaded photos
    project_folder = Path(app.root_path).parent

    instance_folder = project_folder / "instance"
    upload_folder = instance_folder / "uploads"

    os.makedirs(instance_folder, exist_ok=True)
    os.makedirs(upload_folder, exist_ok=True)

    app.config["UPLOAD_FOLDER"] = str(upload_folder)

    # Initialize Flask extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    login_manager.login_view = "main.login"
    # Strong session protection helps reject a session copied to another browser/device.
    login_manager.session_protection = "strong"
    login_manager.login_message_category = "error"

    # Register website routes
    from app.routes import main
    app.register_blueprint(main)

    # Serve uploaded product photos
    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            filename
        )

    # Create database tables
    with app.app_context():
        db.create_all()

        # Add profile fields to existing databases without deleting user data.
        user_columns = {column["name"] for column in inspect(db.engine).get_columns("user")}
        existing_user_columns = {
            "bio": "ALTER TABLE user ADD COLUMN bio TEXT",
            "facebook_url": "ALTER TABLE user ADD COLUMN facebook_url VARCHAR(500)",
            "profile_photo": "ALTER TABLE user ADD COLUMN profile_photo VARCHAR(255)",
            "student_id": "ALTER TABLE user ADD COLUMN student_id VARCHAR(20)",
            "program": "ALTER TABLE user ADD COLUMN program VARCHAR(100)",
            "year_level": "ALTER TABLE user ADD COLUMN year_level VARCHAR(30)",
            "role": "ALTER TABLE user ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'student'",
            "eligibility_status": "ALTER TABLE user ADD COLUMN eligibility_status VARCHAR(20) NOT NULL DEFAULT 'pending'",
            "account_status": "ALTER TABLE user ADD COLUMN account_status VARCHAR(20) NOT NULL DEFAULT 'active'",
            "is_active": "ALTER TABLE user ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1",
            "is_admin": "ALTER TABLE user ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0",
        }
        for column_name, statement in existing_user_columns.items():
            if column_name not in user_columns:
                db.session.execute(text(statement))
        # Give existing users unique private legacy markers; new signups require a TUPM ID.
        db.session.execute(text("UPDATE user SET student_id = 'LEGACY-' || id WHERE student_id IS NULL"))
        db.session.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_user_student_id ON user (student_id)"))
        db.session.commit()

        # Add the default selectable categories when the database is first created.
        from app.routes import seed_categories
        seed_categories()

    return app

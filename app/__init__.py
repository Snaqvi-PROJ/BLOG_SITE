import os
import secrets

import click
from flask import Flask, render_template, request, url_for
from flask_login import LoginManager, current_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, text

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    database_url = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(app.instance_path, "blog.sqlite"),
    )
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "").lower()
        in {"1", "true", "yes"},
        ADMIN_EMAIL=(os.environ.get("ADMIN_EMAIL") or "").strip().lower(),
        API_TOKEN_MAX_AGE=86400,
        CORS_ALLOWED_ORIGINS=[
            origin.strip().rstrip("/")
            for origin in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",")
            if origin.strip()
        ],
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access that page."
    login_manager.login_message_category = "info"
    csrf.init_app(app)

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            user = db.session.get(User, int(user_id))
            return user if user is not None and user.is_active else None
        except (TypeError, ValueError):
            return None

    from app.auth import bp as auth_bp
    from app.blog import bp as blog_bp
    from app.api import bp as api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(blog_bp)
    csrf.exempt(api_bp)
    app.register_blueprint(api_bp)

    @app.after_request
    def add_api_cors_headers(response):
        origin = request.headers.get("Origin", "").rstrip("/")
        if origin and origin in app.config["CORS_ALLOWED_ORIGINS"]:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
            response.headers.add("Vary", "Origin")
        return response

    @app.context_processor
    def inject_site_helpers():
        def site_url(endpoint, **values):
            if not app.config.get("STATIC_EXPORT"):
                return url_for(endpoint, **values)

            relative_root = "../" * app.config.get("STATIC_PAGE_DEPTH", 0)
            if endpoint == "blog.index":
                return relative_root + "index.html"
            if endpoint == "blog.view_post":
                return relative_root + f"posts/{values['post_id']}/"
            if endpoint == "static":
                return relative_root + url_for(endpoint, **values).lstrip("/")
            return url_for(endpoint, **values)

        return {
            "site_url": site_url,
            "static_export": app.config.get("STATIC_EXPORT", False),
            "site_admin": (
                current_user.is_authenticated
                and bool(app.config.get("ADMIN_EMAIL"))
                and current_user.email == app.config["ADMIN_EMAIL"]
            ),
        }

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.cli.command("init-db")
    def init_db_command():
        """Create the database tables."""
        db.create_all()
        user_columns = {column["name"] for column in inspect(db.engine).get_columns("user")}
        if "is_active" not in user_columns:
            preparer = db.engine.dialect.identifier_preparer
            table_name = preparer.quote(User.__tablename__)
            column_name = preparer.quote("is_active")
            with db.engine.begin() as connection:
                connection.execute(
                    text(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} "
                        "BOOLEAN NOT NULL DEFAULT TRUE"
                    )
                )
        print("Database tables created.")

    @app.cli.command("create-admin")
    def create_admin_command():
        """Create the administrator account configured by ADMIN_EMAIL."""
        admin_email = app.config.get("ADMIN_EMAIL")
        if not admin_email:
            raise click.ClickException("Set ADMIN_EMAIL before creating the administrator account.")
        if User.query.filter_by(email=admin_email).first() is not None:
            raise click.ClickException(f"An account already exists for {admin_email}.")

        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if not 10 <= len(password) <= 128:
            raise click.ClickException("Password must be between 10 and 128 characters.")

        user = User(email=admin_email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Administrator account created for {admin_email}.")

    @app.cli.command("export-pages")
    @click.option("--output-dir", default="public", show_default=True)
    def export_pages_command(output_dir):
        """Export the public blog as a static site for Pages hosting."""
        from app.static_site import export_static_site

        try:
            page_count = export_static_site(app, output_dir)
        except (OSError, ValueError) as error:
            raise click.ClickException(str(error)) from error
        print(f"Exported {page_count} pages to {output_dir}.")

    return app

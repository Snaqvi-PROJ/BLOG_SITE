import hashlib
import hmac
from datetime import timezone
from functools import wraps

from email_validator import EmailNotValidError, validate_email
from flask import Blueprint, current_app, jsonify, request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import Post, User

bp = Blueprint("api", __name__, url_prefix="/api/v1")
TOKEN_SALT = "commonplace-api-token"


def _error(message, status):
    return jsonify(error=message), status


def _data():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _password_fingerprint(user):
    secret_key = current_app.config["SECRET_KEY"]
    if isinstance(secret_key, str):
        secret_key = secret_key.encode("utf-8")
    return hmac.new(
        secret_key,
        user.password_hash.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=TOKEN_SALT)


def _issue_token(user):
    return _serializer().dumps(
        {"user_id": user.id, "password_fingerprint": _password_fingerprint(user)}
    )


def _current_api_user():
    authorization = request.headers.get("Authorization", "")
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token:
        return None

    try:
        payload = _serializer().loads(
            token,
            max_age=current_app.config["API_TOKEN_MAX_AGE"],
        )
    except BadSignature:
        return None

    if not isinstance(payload, dict) or not isinstance(payload.get("user_id"), int):
        return None

    user = db.session.get(User, payload["user_id"])
    fingerprint = payload.get("password_fingerprint")
    if (
        user is None
        or not user.is_active
        or not isinstance(fingerprint, str)
        or not hmac.compare_digest(fingerprint, _password_fingerprint(user))
    ):
        return None
    return user


def api_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = _current_api_user()
        if user is None:
            return _error("Authentication required.", 401)
        return view(user, *args, **kwargs)

    return wrapped


def api_admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = _current_api_user()
        if user is None:
            return _error("Authentication required.", 401)
        admin_email = current_app.config.get("ADMIN_EMAIL", "")
        if not admin_email or user.email != admin_email:
            return _error("Administrator access required.", 403)
        return view(user, *args, **kwargs)

    return wrapped


def _validate_email(value):
    if not isinstance(value, str):
        return None
    try:
        return validate_email(value.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        return None


def _validate_password(value):
    return isinstance(value, str) and 10 <= len(value) <= 128


def _user_data(user):
    admin_email = current_app.config.get("ADMIN_EMAIL", "")
    return {
        "id": user.id,
        "email": user.email,
        "is_admin": bool(admin_email and user.email == admin_email),
    }


def _post_data(post, viewer=None):
    created_at = post.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return {
        "id": post.id,
        "title": post.title,
        "body": post.body,
        "author_id": post.author_id,
        "author_email": post.author.email,
        "created_at": created_at.isoformat(),
        "can_edit": viewer is not None and viewer.id == post.author_id,
    }


def _post_or_error(post_id):
    post = db.session.get(Post, post_id)
    if post is None:
        return None, _error("Post not found.", 404)
    return post, None


@bp.post("/auth/register")
def register():
    payload = _data()
    email = _validate_email(payload.get("email"))
    password = payload.get("password")
    if email is None:
        return _error("Enter a valid email address.", 400)
    if not _validate_password(password):
        return _error("Password must be between 10 and 128 characters.", 400)
    if email == current_app.config.get("ADMIN_EMAIL"):
        return _error("The administrator account must be created by the site operator.", 403)
    if User.query.filter_by(email=email).first() is not None:
        return _error("An account with that email already exists.", 409)

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _error("An account with that email already exists.", 409)
    return jsonify(token=_issue_token(user), user=_user_data(user)), 201


@bp.post("/auth/login")
def login():
    payload = _data()
    email = _validate_email(payload.get("email"))
    password = payload.get("password")
    user = User.query.filter_by(email=email).first() if email else None
    if user is None or not user.is_active or not isinstance(password, str) or not user.check_password(password):
        return _error("Invalid email or password.", 401)
    return jsonify(token=_issue_token(user), user=_user_data(user))


@bp.get("/auth/me")
@api_login_required
def current_account(user):
    return jsonify(user=_user_data(user))


@bp.get("/health")
def health():
    return jsonify(status="ok")


@bp.post("/auth/password")
@api_login_required
def change_password(user):
    password = _data().get("new_password")
    if not _validate_password(password):
        return _error("Password must be between 10 and 128 characters.", 400)
    user.set_password(password)
    db.session.commit()
    return jsonify(message="Password updated. Log in again with your new password.")


@bp.get("/posts")
def list_posts():
    viewer = _current_api_user()
    posts = Post.query.order_by(Post.created_at.desc(), Post.id.desc()).all()
    return jsonify(posts=[_post_data(post, viewer) for post in posts])


@bp.post("/posts")
@api_login_required
def create_post(user):
    payload = _data()
    title = payload.get("title")
    body = payload.get("body")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 160:
        return _error("Title is required and must be at most 160 characters.", 400)
    if not isinstance(body, str) or not body.strip() or len(body.strip()) > 20000:
        return _error("Body is required and must be at most 20000 characters.", 400)

    post = Post(title=title.strip(), body=body.strip(), author_id=user.id)
    db.session.add(post)
    db.session.commit()
    return jsonify(post=_post_data(post, user)), 201


@bp.get("/posts/<int:post_id>")
def get_post(post_id):
    post, error = _post_or_error(post_id)
    if error:
        return error
    return jsonify(post=_post_data(post, _current_api_user()))


@bp.patch("/posts/<int:post_id>")
@api_login_required
def update_post(user, post_id):
    post, error = _post_or_error(post_id)
    if error:
        return error
    if post.author_id != user.id:
        return _error("You may only edit your own posts.", 403)

    payload = _data()
    title = payload.get("title")
    body = payload.get("body")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 160:
        return _error("Title is required and must be at most 160 characters.", 400)
    if not isinstance(body, str) or not body.strip() or len(body.strip()) > 20000:
        return _error("Body is required and must be at most 20000 characters.", 400)
    post.title = title.strip()
    post.body = body.strip()
    db.session.commit()
    return jsonify(post=_post_data(post, user))


@bp.delete("/posts/<int:post_id>")
@api_login_required
def delete_post(user, post_id):
    post, error = _post_or_error(post_id)
    if error:
        return error
    if post.author_id != user.id:
        return _error("You may only delete your own posts.", 403)
    db.session.delete(post)
    db.session.commit()
    return jsonify(message="Post deleted.")


@bp.get("/admin/users")
@api_admin_required
def list_users(admin):
    users = User.query.order_by(User.email).all()
    return jsonify(
        users=[
            {**_user_data(user), "is_active": user.is_active, "is_admin": user.email == admin.email}
            for user in users
        ]
    )


@bp.patch("/admin/users/<int:user_id>/status")
@api_admin_required
def set_user_status(admin, user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return _error("Account not found.", 404)
    if user.email == admin.email:
        return _error("The administrator account cannot be disabled.", 400)

    is_active = _data().get("is_active")
    if not isinstance(is_active, bool):
        return _error("is_active must be a boolean.", 400)
    user.is_active = is_active
    db.session.commit()
    return jsonify(user={**_user_data(user), "is_active": user.is_active})


@bp.post("/admin/users/<int:user_id>/password")
@api_admin_required
def reset_user_password(admin, user_id):
    user = db.session.get(User, user_id)
    if user is None:
        return _error("Account not found.", 404)
    if user.id == admin.id:
        return _error("Use your account password settings to change your own password.", 400)
    password = _data().get("new_password")
    if not _validate_password(password):
        return _error("Password must be between 10 and 128 characters.", 400)
    user.set_password(password)
    db.session.commit()
    return jsonify(message=f"Password reset for {user.email}.")

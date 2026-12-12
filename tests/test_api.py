from app import db
from app.models import User


def register_api(client, email="writer@example.com", password="long-enough-password"):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )


def login_api(client, email, password):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    return response.json["token"] if response.status_code == 200 else None


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_api_registration_login_and_owner_only_post_management(client):
    registered = register_api(client)
    assert registered.status_code == 201
    writer_token = registered.json["token"]
    assert client.get("/api/v1/auth/me", headers=bearer(writer_token)).json["user"]["email"] == (
        "writer@example.com"
    )

    created = client.post(
        "/api/v1/posts",
        headers=bearer(writer_token),
        json={"title": "API story", "body": "Posted from the Pages frontend."},
    )
    assert created.status_code == 201
    post_id = created.json["post"]["id"]
    assert created.json["post"]["can_edit"] is True
    assert client.get("/api/v1/posts").json["posts"][0]["title"] == "API story"

    reader_token = register_api(client, email="reader@example.com").json["token"]
    denied = client.patch(
        f"/api/v1/posts/{post_id}",
        headers=bearer(reader_token),
        json={"title": "Changed", "body": "Not mine"},
    )
    assert denied.status_code == 403

    updated = client.patch(
        f"/api/v1/posts/{post_id}",
        headers=bearer(writer_token),
        json={"title": "Updated story", "body": "Updated content."},
    )
    assert updated.status_code == 200
    assert updated.json["post"]["title"] == "Updated story"
    assert client.delete(
        f"/api/v1/posts/{post_id}", headers=bearer(writer_token)
    ).status_code == 200


def test_api_admin_controls_status_and_resets_password(app, client):
    app.config["ADMIN_EMAIL"] = "admin@example.com"
    with app.app_context():
        admin = User(email="admin@example.com")
        admin.set_password("long-enough-password")
        db.session.add(admin)
        db.session.commit()

    target_response = register_api(client)
    target_token = target_response.json["token"]
    admin_token = login_api(client, "admin@example.com", "long-enough-password")
    admin_headers = bearer(admin_token)
    user_id = target_response.json["user"]["id"]

    with app.app_context():
        admin_id = db.session.execute(
            db.select(User.id).where(User.email == "admin@example.com")
        ).scalar_one()
    self_reset = client.post(
        f"/api/v1/admin/users/{admin_id}/password",
        headers=admin_headers,
        json={"new_password": "a-new-long-password"},
    )
    assert self_reset.status_code == 400

    disabled = client.patch(
        f"/api/v1/admin/users/{user_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert disabled.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(target_token)).status_code == 401
    assert login_api(client, "writer@example.com", "long-enough-password") is None

    enabled = client.patch(
        f"/api/v1/admin/users/{user_id}/status",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert enabled.json["user"]["is_active"] is True

    reset = client.post(
        f"/api/v1/admin/users/{user_id}/password",
        headers=admin_headers,
        json={"new_password": "a-new-long-password"},
    )
    assert reset.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(target_token)).status_code == 401
    assert login_api(client, "writer@example.com", "a-new-long-password")


def test_api_cors_only_allows_configured_pages_origins(app, client):
    app.config["CORS_ALLOWED_ORIGINS"] = ["https://example.github.io"]

    allowed = client.options(
        "/api/v1/posts",
        headers={
            "Origin": "https://example.github.io",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert allowed.headers["Access-Control-Allow-Origin"] == "https://example.github.io"

    denied = client.options(
        "/api/v1/posts",
        headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert "Access-Control-Allow-Origin" not in denied.headers

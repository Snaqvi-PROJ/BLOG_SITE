from app import db
from app.models import Post, User


def register(client, csrf_token_for, email="writer@example.com", password="long-enough-password"):
    return client.post(
        "/auth/register",
        data={
            "csrf_token": csrf_token_for(client, "/auth/register"),
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


def login(client, csrf_token_for, email="writer@example.com", password="long-enough-password"):
    return client.post(
        "/auth/login",
        data={
            "csrf_token": csrf_token_for(client, "/auth/login"),
            "email": email,
            "password": password,
        },
        follow_redirects=True,
    )


def create_post(client, csrf_token_for, title="A thoughtful note", body="A story for everyone."):
    return client.post(
        "/posts/new",
        data={
            "csrf_token": csrf_token_for(client, "/posts/new"),
            "title": title,
            "body": body,
        },
        follow_redirects=True,
    )


def test_registration_normalizes_email_and_stores_password_hash(client, app, csrf_token_for):
    response = register(client, csrf_token_for, email="  Writer@Example.COM ")
    assert response.status_code == 200
    assert b"Your account is ready" in response.data

    with app.app_context():
        user = db.session.execute(db.select(User)).scalar_one()
        assert user.email == "writer@example.com"
        assert user.password_hash != "long-enough-password"
        assert user.check_password("long-enough-password")


def test_duplicate_registration_and_invalid_login_are_rejected(client, csrf_token_for):
    register(client, csrf_token_for)
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    duplicate = register(client, csrf_token_for, email="WRITER@example.com")
    assert b"already exists" in duplicate.data

    response = login(client, csrf_token_for, password="wrong-password")
    assert b"Invalid email or password." in response.data


def test_password_reset_requires_login_and_changes_only_authenticated_user_password(
    client, csrf_token_for, app
):
    anonymous_response = client.get("/auth/password/reset")
    assert anonymous_response.status_code == 302
    assert "/auth/login" in anonymous_response.headers["Location"]

    register(client, csrf_token_for)
    page = client.get("/auth/password/reset")
    assert page.status_code == 200
    assert b'name="new_password"' in page.data
    assert b'name="confirm_password"' not in page.data
    assert b'name="password"' not in page.data

    response = client.post(
        "/auth/password/reset",
        data={
            "csrf_token": csrf_token_for(client, "/auth/password/reset"),
            "new_password": "an-even-longer-password",
        },
        follow_redirects=True,
    )
    assert b"Your password has been reset." in response.data

    with app.app_context():
        user = db.session.execute(db.select(User)).scalar_one()
        assert user.check_password("an-even-longer-password")
        assert not user.check_password("long-enough-password")


def test_admin_can_reset_an_account_password_from_single_field_page(
    client, csrf_token_for, app
):
    app.config["ADMIN_EMAIL"] = "admin@example.com"
    register(client, csrf_token_for)
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    with app.app_context():
        admin = User(email="admin@example.com")
        admin.set_password("long-enough-password")
        db.session.add(admin)
        db.session.commit()
    login(client, csrf_token_for, email="admin@example.com")

    accounts = client.get("/auth/admin/users")
    assert accounts.status_code == 200
    assert b"writer@example.com" in accounts.data
    assert b"admin@example.com" in accounts.data

    reset_path = "/auth/admin/users/1/reset-password"
    reset_page = client.get(reset_path)
    assert reset_page.status_code == 200
    assert b'name="new_password"' in reset_page.data
    assert b'name="confirm_password"' not in reset_page.data
    assert b'name="password"' not in reset_page.data

    response = client.post(
        reset_path,
        data={
            "csrf_token": csrf_token_for(client, reset_path),
            "new_password": "a-new-long-password",
        },
        follow_redirects=True,
    )
    assert b"Password reset for writer@example.com." in response.data

    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    assert b"Invalid email or password." in login(
        client, csrf_token_for, password="long-enough-password"
    ).data
    assert b"You are now logged in." in login(
        client, csrf_token_for, password="a-new-long-password"
    ).data


def test_admin_password_reset_is_forbidden_to_non_admin(client, csrf_token_for, app):
    app.config["ADMIN_EMAIL"] = "admin@example.com"
    register(client, csrf_token_for)
    denied = client.get("/auth/admin/users")
    assert denied.status_code == 403


def test_admin_can_disable_and_enable_users_and_disabled_users_cannot_log_in(
    client, app, csrf_token_for
):
    app.config["ADMIN_EMAIL"] = "admin@example.com"
    register(client, csrf_token_for)
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    with app.app_context():
        admin = User(email="admin@example.com")
        admin.set_password("long-enough-password")
        db.session.add(admin)
        db.session.commit()

    admin_login = login(client, csrf_token_for, email="admin@example.com")
    assert b"You are now logged in." in admin_login.data
    assert client.get("/auth/admin/users").status_code == 200

    disabled = client.post(
        "/auth/admin/users/1/toggle",
        data={"csrf_token": csrf_token_for(client, "/auth/admin/users")},
        follow_redirects=True,
    )
    assert b"Account for writer@example.com has been disabled." in disabled.data
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    assert b"Invalid email or password." in login(client, csrf_token_for).data

    login(client, csrf_token_for, email="admin@example.com")
    enabled = client.post(
        "/auth/admin/users/1/toggle",
        data={"csrf_token": csrf_token_for(client, "/auth/admin/users")},
        follow_redirects=True,
    )
    assert b"Account for writer@example.com has been enabled." in enabled.data
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    assert b"You are now logged in." in login(client, csrf_token_for).data

    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    login(client, csrf_token_for, email="admin@example.com")
    admin_disable = client.post(
        "/auth/admin/users/2/toggle",
        data={"csrf_token": csrf_token_for(client, "/auth/admin/users")},
        follow_redirects=True,
    )
    assert b"cannot be disabled" in admin_disable.data


def test_admin_account_cannot_be_claimed_through_public_registration(
    client, csrf_token_for, app
):
    app.config["ADMIN_EMAIL"] = "admin@example.com"
    response = register(client, csrf_token_for, email="admin@example.com")
    assert b"must be created by the site operator" in response.data

    with app.app_context():
        assert db.session.execute(db.select(User)).scalar_one_or_none() is None


def test_create_admin_cli_requires_configured_admin_and_hashes_password(app):
    app.config["ADMIN_EMAIL"] = "admin@example.com"
    result = app.test_cli_runner().invoke(
        args=["create-admin"],
        input="long-admin-password\nlong-admin-password\n",
    )
    assert result.exit_code == 0

    with app.app_context():
        admin = db.session.execute(db.select(User)).scalar_one()
        assert admin.email == "admin@example.com"
        assert admin.password_hash != "long-admin-password"
        assert admin.check_password("long-admin-password")


def test_posts_are_public_and_creation_requires_login(client, csrf_token_for, app):
    anonymous_response = client.post(
        "/posts/new",
        data={"csrf_token": csrf_token_for(client, "/auth/login"), "title": "No", "body": "No"},
    )
    assert anonymous_response.status_code == 302
    assert "/auth/login" in anonymous_response.headers["Location"]

    register(client, csrf_token_for)
    created = create_post(client, csrf_token_for)
    assert b"Your post has been published." in created.data

    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})
    public_page = client.get("/")
    assert b"A thoughtful note" in public_page.data
    assert b"writer@example.com" in public_page.data
    assert b"A story for everyone." in client.get("/posts/1").data

    with app.app_context():
        assert db.session.execute(db.select(Post)).scalar_one().author.email == "writer@example.com"


def test_only_post_owner_can_edit_or_delete(client, csrf_token_for, app):
    register(client, csrf_token_for)
    create_post(client, csrf_token_for)
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})

    register(client, csrf_token_for, email="other@example.com")
    denied_edit = client.post(
        "/posts/1/edit",
        data={
            "csrf_token": csrf_token_for(client, "/"),
            "title": "Hijacked",
            "body": "Not allowed",
        },
    )
    denied_delete = client.post(
        "/posts/1/delete",
        data={"csrf_token": csrf_token_for(client, "/")},
    )
    assert denied_edit.status_code == 403
    assert denied_delete.status_code == 403

    with app.app_context():
        post = db.session.get(Post, 1)
        assert post.title == "A thoughtful note"
        assert post.body == "A story for everyone."


def test_author_can_log_in_edit_and_delete_own_post(client, csrf_token_for, app):
    register(client, csrf_token_for)
    create_post(client, csrf_token_for)
    client.post("/auth/logout", data={"csrf_token": csrf_token_for(client, "/")})

    logged_in = login(client, csrf_token_for)
    assert b"You are now logged in." in logged_in.data

    edited = client.post(
        "/posts/1/edit",
        data={
            "csrf_token": csrf_token_for(client, "/posts/1/edit"),
            "title": "An updated note",
            "body": "An updated story.",
        },
        follow_redirects=True,
    )
    assert b"An updated note" in edited.data
    deleted = client.post(
        "/posts/1/delete",
        data={"csrf_token": csrf_token_for(client, "/posts/1")},
        follow_redirects=True,
    )
    assert b"Your post has been deleted." in deleted.data

    with app.app_context():
        assert db.session.get(Post, 1) is None


def test_csrf_is_required_for_writes(client):
    response = client.post(
        "/auth/register",
        data={
            "email": "writer@example.com",
            "password": "long-enough-password",
            "confirm_password": "long-enough-password",
        },
    )
    assert response.status_code == 400

from app import db
from app.models import Post, User
from app.static_site import export_static_site


def test_static_export_writes_relative_read_only_pages(app, tmp_path):
    with app.app_context():
        author = User(email="writer@example.com")
        author.set_password("long-enough-password")
        db.session.add(author)
        db.session.flush()
        db.session.add(
            Post(
                title="A thoughtful note",
                body="A story for everyone.",
                author_id=author.id,
            )
        )
        db.session.commit()

    output = tmp_path / "public"
    assert export_static_site(app, output) == 2

    index = (output / "index.html").read_text(encoding="utf-8")
    post = (output / "posts" / "1" / "index.html").read_text(encoding="utf-8")
    assert 'href="posts/1/"' in index
    assert 'href="../../index.html"' in post
    assert 'href="../../static/style.css"' in post
    assert "A story for everyone." in post
    assert "Log in" not in index
    assert "Join" not in index
    assert (output / "static" / "style.css").is_file()
    assert (output / ".nojekyll").is_file()


def test_static_export_rejects_nonempty_output_directory(app, tmp_path):
    output = tmp_path / "public"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")

    try:
        export_static_site(app, output)
    except ValueError as error:
        assert "must be empty" in str(error)
    else:
        raise AssertionError("Expected a non-empty output directory to be rejected")

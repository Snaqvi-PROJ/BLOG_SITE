import shutil
from pathlib import Path

from app import db
from app.models import Post


def export_static_site(app, output_dir):
    output = Path(output_dir)
    if output.exists():
        if not output.is_dir():
            raise ValueError(f"Output path is not a directory: {output}")
        if any(output.iterdir()):
            raise ValueError(f"Output directory must be empty: {output}")

    with app.app_context():
        post_ids = db.session.execute(
            db.select(Post.id).order_by(Post.created_at.desc(), Post.id.desc())
        ).scalars().all()

    previous_static_export = app.config.get("STATIC_EXPORT")
    previous_page_depth = app.config.get("STATIC_PAGE_DEPTH")
    app.config.update(STATIC_EXPORT=True, STATIC_PAGE_DEPTH=0)
    try:
        with app.test_client() as client:
            index_response = client.get("/")
            if index_response.status_code != 200:
                raise ValueError(
                    f"Could not export the home page: HTTP {index_response.status_code}"
                )

            rendered_posts = []
            app.config["STATIC_PAGE_DEPTH"] = 2
            for post_id in post_ids:
                response = client.get(f"/posts/{post_id}")
                if response.status_code != 200:
                    raise ValueError(
                        f"Could not export post {post_id}: HTTP {response.status_code}"
                    )
                rendered_posts.append((post_id, response.data))
    finally:
        app.config.pop("STATIC_EXPORT", None)
        if previous_static_export is not None:
            app.config["STATIC_EXPORT"] = previous_static_export
        app.config.pop("STATIC_PAGE_DEPTH", None)
        if previous_page_depth is not None:
            app.config["STATIC_PAGE_DEPTH"] = previous_page_depth

    output.mkdir(parents=True, exist_ok=True)
    (output / "index.html").write_bytes(index_response.data)
    (output / ".nojekyll").write_text("", encoding="utf-8")
    for post_id, content in rendered_posts:
        post_directory = output / "posts" / str(post_id)
        post_directory.mkdir(parents=True, exist_ok=True)
        (post_directory / "index.html").write_bytes(content)

    shutil.copytree(
        app.static_folder,
        output / "static",
        dirs_exist_ok=True,
    )
    return 1 + len(rendered_posts)

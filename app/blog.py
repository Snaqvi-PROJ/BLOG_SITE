from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app import db
from app.forms import PostForm
from app.models import Post

bp = Blueprint("blog", __name__)


def _owned_post_or_404(post_id):
    post = db.get_or_404(Post, post_id)
    if post.author_id != current_user.id:
        abort(403)
    return post


@bp.route("/")
def index():
    posts = Post.query.order_by(Post.created_at.desc(), Post.id.desc()).all()
    return render_template("blog/index.html", posts=posts)


@bp.route("/posts/new", methods=["GET", "POST"])
@login_required
def create_post():
    form = PostForm()
    if form.validate_on_submit():
        post = Post(
            title=form.title.data.strip(),
            body=form.body.data.strip(),
            author_id=current_user.id,
        )
        db.session.add(post)
        db.session.commit()
        flash("Your post has been published.", "success")
        return redirect(url_for("blog.index"))
    return render_template("blog/post_form.html", form=form, heading="Write a post")


@bp.route("/posts/<int:post_id>")
def view_post(post_id):
    post = db.get_or_404(Post, post_id)
    return render_template("blog/post.html", post=post)


@bp.route("/posts/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = _owned_post_or_404(post_id)
    form = PostForm(obj=post)
    if form.validate_on_submit():
        post.title = form.title.data.strip()
        post.body = form.body.data.strip()
        db.session.commit()
        flash("Your post has been updated.", "success")
        return redirect(url_for("blog.view_post", post_id=post.id))
    return render_template("blog/post_form.html", form=form, heading="Edit post")


@bp.route("/posts/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):
    post = _owned_post_or_404(post_id)
    db.session.delete(post)
    db.session.commit()
    flash("Your post has been deleted.", "success")
    return redirect(url_for("blog.index"))

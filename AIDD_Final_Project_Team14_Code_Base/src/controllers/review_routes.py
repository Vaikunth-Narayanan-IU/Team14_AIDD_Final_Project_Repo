from datetime import datetime

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from ..extensions import db
from ..models.booking import Booking
from ..models.review import Review
from ..forms.review_forms import ReviewForm

reviews_bp = Blueprint("reviews", __name__, template_folder="../views/reviews")

@reviews_bp.route("/booking/<int:booking_id>/new", methods=["GET", "POST"])
@login_required
def new_review(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user.user_id:
        flash("You can only review your own bookings", "danger")
        return redirect(url_for("home"))

    if booking.review:
        flash("You already submitted feedback for this booking.", "info")
        return redirect(url_for("bookings.my_bookings"))

    if booking.status not in ("approved", "completed") or booking.end_time > datetime.utcnow():
        flash("You can review this resource after the visit is completed.", "warning")
        return redirect(url_for("bookings.my_bookings"))

    form = ReviewForm()
    host_id = booking.resource.owner_id if booking.resource else None
    show_host_feedback = bool(host_id)
    if form.validate_on_submit():
        review = Review(
            booking_id=booking_id,
            resource_id=booking.resource_id,
            reviewer_id=current_user.user_id,
            rating=form.rating.data,
            comment=form.comment.data.strip() if form.comment.data else None,
            host_id=host_id,
            host_rating=form.host_rating.data if show_host_feedback else None,
            host_comment=form.host_comment.data.strip() if (show_host_feedback and form.host_comment.data) else None,
        )
        db.session.add(review)
        booking.status = "completed"
        db.session.commit()
        flash("Thanks for your feedback!", "success")
        return redirect(url_for("bookings.my_bookings"))

    return render_template(
        "reviews/new_review.html",
        booking=booking,
        form=form,
        show_host_feedback=show_host_feedback,
    )

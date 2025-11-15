from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from ..services.access_control import role_required
from ..integrations.analytics.usage_reports import get_analytics_summary
from ..extensions import db
from ..models.user import User
from ..models.resource import Resource
from ..models.booking import Booking
from ..models.review import Review

admin_bp = Blueprint("admin", __name__, template_folder="../views/admin")

@admin_bp.get("/")
@login_required
@role_required("admin", "staff")
def dashboard():
    user_count = User.query.count()
    resource_count = Resource.query.count()
    booking_count = Booking.query.count()
    review_count = Review.query.count()

    # Simple recent lists for moderation/overview
    recent_bookings = Booking.query.order_by(Booking.created_at.desc()).limit(5).all()
    recent_reviews = Review.query.order_by(Review.created_at.desc()).limit(5).all()
    
    # Analytics summary (last 30 days)
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=30)
    analytics = get_analytics_summary(start_date, end_date)
    
    return render_template(
        "admin/dashboard.html",
        user_count=user_count,
        resource_count=resource_count,
        booking_count=booking_count,
        review_count=review_count,
        recent_bookings=recent_bookings,
        recent_reviews=recent_reviews,
        analytics=analytics,
    )

@admin_bp.get("/users")
@login_required
@role_required("admin", "staff")
def manage_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=users)

@admin_bp.post("/users/<int:user_id>/role")
@login_required
@role_required("admin")
def update_user_role(user_id):
    user = User.query.get_or_404(user_id)
    role = request.form.get("role")
    if role not in ("student", "staff", "admin"):
        flash("Invalid role.", "warning")
        return redirect(url_for("admin.manage_users"))
    user.role = role
    db.session.commit()
    flash(f"Updated {user.name}'s role to {role}.", "success")
    return redirect(url_for("admin.manage_users"))

@admin_bp.get("/resources")
@login_required
@role_required("admin", "staff")
def manage_resources():
    resources = Resource.query.order_by(Resource.created_at.desc()).all()
    return render_template("admin/resources.html", resources=resources)

@admin_bp.post("/resources/<int:resource_id>/status")
@login_required
@role_required("admin", "staff")
def update_resource_status(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    status = request.form.get("status")
    if status not in ("draft", "published", "archived"):
        flash("Invalid status.", "warning")
        return redirect(url_for("admin.manage_resources"))
    resource.status = status
    db.session.commit()
    flash("Resource status updated.", "success")
    return redirect(url_for("admin.manage_resources"))

@admin_bp.get("/bookings")
@login_required
@role_required("admin", "staff")
def manage_bookings():
    bookings = Booking.query.order_by(Booking.start_time.desc()).limit(100).all()
    return render_template("admin/bookings.html", bookings=bookings)

@admin_bp.post("/reviews/<int:review_id>/delete")
@login_required
@role_required("admin", "staff")
def delete_review(review_id):
    review = Review.query.get_or_404(review_id)
    db.session.delete(review)
    db.session.commit()
    flash("Review removed.", "info")
    return redirect(url_for("admin.manage_reviews"))

@admin_bp.get("/reviews")
@login_required
@role_required("admin", "staff")
def manage_reviews():
    reviews = Review.query.order_by(Review.created_at.desc()).limit(100).all()
    return render_template("admin/reviews.html", reviews=reviews)


@admin_bp.get("/analytics")
@login_required
@role_required("admin", "staff")
def analytics_dashboard():
    days = request.args.get("days", type=int, default=30)
    if days <= 0:
        days = 30
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)
    analytics = get_analytics_summary(start_date, end_date)

    total_bookings = sum(analytics["bookings_by_category"].values())
    dept_breakdown = analytics["bookings_by_department"]
    distinct_departments = len([
        k for k in dept_breakdown.keys() if k and k != "No Department"
    ])
    top_resource = analytics["top_resources"][0] if analytics["top_resources"] else None

    headline = {
        "total_bookings": total_bookings,
        "distinct_departments": distinct_departments,
        "top_resource": top_resource,
    }

    return render_template(
        "admin/analytics.html",
        analytics=analytics,
        headline=headline,
        range_days=days,
    )

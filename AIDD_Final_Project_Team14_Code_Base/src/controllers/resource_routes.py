from datetime import datetime, timedelta
import os
from werkzeug.utils import secure_filename
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from ..data_access.resources_dal import create_resource, get_resource, update_resource, delete_resource
from ..services.search_service import search_resources
from ..services.access_control import role_required, staff_or_above_required, can_manage_resource
from ..services.rating_service import (
    get_average_rating_for_resource,
    get_average_host_rating,
    build_resource_rating_map,
    build_host_rating_map,
)
from ..forms.resource_forms import ResourceForm
from ..models.resource import serialize_resource_list
from ..models.review import Review
from ..models.booking import Booking
from ..integrations.calendar_sync.ical_export import generate_ical_for_resource
from ..integrations.adv_search.google_custom_search import enrich_search_results, is_google_search_enabled

resources_bp = Blueprint("resources", __name__, template_folder="../views/resources")

def _parse_datetime(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


@resources_bp.get("/")
def list_resources():
    q = request.args.get("q")
    category = request.args.get("category")
    location = request.args.get("location")
    capacity = request.args.get("capacity", type=int)
    order_by = request.args.get("order_by", "recent")
    status_filter = request.args.get("status")
    statuses = None
    if status_filter:
        statuses = [status_filter]
    elif current_user.is_authenticated and current_user.role in ("admin", "staff"):
        selected = [s for s in request.args.getlist("status") if s]
        statuses = selected or None

    # Optional availability window
    start_time = _parse_datetime(request.args.get("start_time"))
    end_time = _parse_datetime(request.args.get("end_time"))
    if start_time and not end_time:
        end_time = start_time + timedelta(hours=1)

    results = search_resources(
        keyword=q,
        category=category,
        location=location,
        min_capacity=capacity,
        availability_start=start_time,
        availability_end=end_time,
        sort_by=order_by,
        statuses=statuses,
    )
    rating_map = build_resource_rating_map([res.resource_id for res in results])
    top_rated_ids = {
        rid
        for rid, metrics in rating_map.items()
        if metrics["count"] >= 3 and metrics["avg"] >= 4
    }

    owner_ids = [res.owner_id for res in results if res.owner_id]
    host_rating_map = build_host_rating_map(owner_ids)
    top_host_ids = {
        hid
        for hid, metrics in host_rating_map.items()
        if metrics["count"] >= 3 and metrics["avg"] >= 4
    }
    
    # Optional Google search enrichment
    external_results = None
    if q and is_google_search_enabled():
        from ..integrations.adv_search.google_custom_search import search_google
        external_results = search_google(q, num_results=5)
    
    return render_template(
        "resources/list.html",
        resources=results,
        status_filter=status_filter,
        selected_statuses=statuses,
        resource_ratings=rating_map,
        top_rated_ids=top_rated_ids,
        host_rating_map=host_rating_map,
        top_host_ids=top_host_ids,
        external_results=external_results,
        google_search_enabled=is_google_search_enabled(),
    )

@resources_bp.get("/<int:resource_id>")
def resource_detail(resource_id):
    resource = get_resource(resource_id)
    if not resource:
        flash("Resource not found", "warning")
        return redirect(url_for("resources.list_resources"))
    avg_rating, count = get_average_rating_for_resource(resource_id)
    host_avg_rating, host_review_count = (0, 0)
    if resource.owner_id:
        host_avg_rating, host_review_count = get_average_host_rating(resource.owner_id)
    is_top_rated_resource = count >= 3 and avg_rating >= 4
    is_top_host = bool(resource.owner_id and host_review_count >= 3 and host_avg_rating >= 4)
    recent_reviews = (
        Review.query.filter_by(resource_id=resource_id)
        .order_by(Review.created_at.desc())
        .limit(3)
        .all()
    )
    
    # Check if current user has reviewable bookings
    reviewable_booking = None
    if current_user.is_authenticated:
        from datetime import datetime
        user_bookings = Booking.query.filter_by(
            user_id=current_user.user_id,
            resource_id=resource_id
        ).filter(
            Booking.status.in_(["approved", "completed"])
        ).all()
        
        for booking in user_bookings:
            if not booking.review and booking.end_time <= datetime.utcnow():
                reviewable_booking = booking
                break
    
    return render_template(
        "resources/detail.html",
        resource=resource,
        avg_rating=avg_rating,
        review_count=count,
        host_avg_rating=host_avg_rating,
        host_review_count=host_review_count,
        is_top_rated_resource=is_top_rated_resource,
        is_top_host=is_top_host,
        recent_reviews=recent_reviews,
        reviewable_booking=reviewable_booking,
    )

def _handle_image_uploads(form, resource_id=None):
    """Handle image file uploads and return list of image URLs."""
    image_urls = []
    
    # Handle uploaded files - check if files were uploaded
    upload_folder = os.path.join(current_app.static_folder, 'uploads', 'resources')
    os.makedirs(upload_folder, exist_ok=True)
    
    # Get files from request (multiple file upload)
    files = request.files.getlist(form.image_files.name)
    for file in files:
        if file and file.filename:
            # Check file size (5MB limit)
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            file.seek(0)
            
            if file_size > 5 * 1024 * 1024:  # 5MB
                flash(f"File {file.filename} is too large. Maximum size is 5MB.", "warning")
                continue
            
            # Generate unique filename
            filename = secure_filename(file.filename)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            name, ext = os.path.splitext(filename)
            unique_filename = f"{timestamp}_{name}{ext}"
            filepath = os.path.join(upload_folder, unique_filename)
            
            # Save file
            file.save(filepath)
            
            # Generate URL (relative to static folder)
            image_urls.append(f"/static/uploads/resources/{unique_filename}")
    
    # Add URL-based images
    url_images = form.image_list()
    image_urls.extend(url_images)
    
    return image_urls


@resources_bp.route("/create", methods=["GET", "POST"])
@login_required
@staff_or_above_required
def resource_create():
    form = ResourceForm()
    if form.validate_on_submit():
        # Handle image uploads
        image_urls = _handle_image_uploads(form)
        
        payload = {
            "owner_id": current_user.user_id,
            "title": form.title.data.strip(),
            "description": form.description.data,
            "category": form.category.data,
            "location": form.location.data,
            "capacity": form.capacity.data,
            "images": serialize_resource_list(image_urls),
            "availability_rules": serialize_resource_list(form.availability_list()),
            "equipment": serialize_resource_list(form.equipment_list()),
            "status": form.status.data,
            "is_restricted": form.is_restricted.data,
        }
        resource = create_resource(**payload)
        flash("Resource created", "success")
        return redirect(url_for("resources.resource_detail", resource_id=resource.resource_id))
    return render_template("resources/form.html", resource=None, form=form, is_edit=False)

@resources_bp.route("/<int:resource_id>/edit", methods=["GET", "POST"])
@login_required
def resource_edit(resource_id):
    resource = get_resource(resource_id)
    if not resource:
        flash("Resource not found", "warning")
        return redirect(url_for("resources.list_resources"))
    # Only owner or admin/staff/faculty can edit
    if not can_manage_resource(current_user, resource):
        flash("You do not have permission to edit this resource", "danger")
        return redirect(url_for("resources.resource_detail", resource_id=resource_id))

    form = ResourceForm()
    if request.method == "GET":
        form.from_resource(resource)

    if form.validate_on_submit():
        # Handle image uploads
        image_urls = _handle_image_uploads(form, resource_id=resource_id)
        
        update_resource(
            resource,
            title=form.title.data.strip(),
            description=form.description.data,
            category=form.category.data,
            location=form.location.data,
            capacity=form.capacity.data,
            images=serialize_resource_list(image_urls),
            availability_rules=serialize_resource_list(form.availability_list()),
            equipment=serialize_resource_list(form.equipment_list()),
            status=form.status.data,
            is_restricted=form.is_restricted.data,
        )
        flash("Resource updated", "success")
        return redirect(url_for("resources.resource_detail", resource_id=resource_id))
    return render_template("resources/form.html", resource=resource, form=form, is_edit=True)

@resources_bp.post("/<int:resource_id>/delete")
@login_required
def resource_delete(resource_id):
    resource = get_resource(resource_id)
    if not resource:
        flash("Resource not found", "warning")
        return redirect(url_for("resources.list_resources"))
    if not can_manage_resource(current_user, resource):
        flash("You do not have permission to delete this resource", "danger")
        return redirect(url_for("resources.resource_detail", resource_id=resource_id))
    delete_resource(resource)
    flash("Resource deleted", "success")
    return redirect(url_for("resources.list_resources"))


@resources_bp.get("/<int:resource_id>/ical")
def resource_ical(resource_id):
    """Export resource's bookings as iCal."""
    resource = get_resource(resource_id)
    if not resource:
        flash("Resource not found", "warning")
        return redirect(url_for("resources.list_resources"))
    
    ical_content = generate_ical_for_resource(resource)
    
    from flask import Response
    response = Response(ical_content, mimetype="text/calendar")
    response.headers["Content-Disposition"] = f"attachment; filename={resource.title.replace(' ', '_')}_bookings.ics"
    return response

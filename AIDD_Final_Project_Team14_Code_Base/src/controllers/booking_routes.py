from collections import defaultdict
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from ..data_access.bookings_dal import (
    get_bookings_for_user,
    get_pending_bookings_for_review,
    get_booking,
    update_booking_status,
)
from ..data_access.resources_dal import get_resource
from ..services.booking_service import create_booking_with_workflow, can_book
from ..services.waitlist_service import add_to_waitlist, check_and_promote_waitlist
from ..data_access.waitlist_dal import get_waitlist_entries_for_resource, delete_waitlist_entry
from ..forms.booking_forms import BookingRequestForm
from ..services.notification_service import send_booking_notification
from ..services.access_control import role_required
from ..integrations.calendar_sync.ical_export import generate_ical_for_bookings

bookings_bp = Blueprint("bookings", __name__, template_folder="../views/bookings")

@bookings_bp.get("/calendar")
@login_required
def calendar_view():
    bookings = get_bookings_for_user(current_user.user_id)
    grouped = defaultdict(list)
    for booking in bookings:
        day_key = booking.start_time.date()
        grouped[day_key].append(booking)
    sorted_days = sorted(grouped.items(), key=lambda item: item[0])
    return render_template("bookings/calendar.html", grouped=sorted_days, bookings=bookings)

@bookings_bp.route("/resource/<int:resource_id>/new", methods=["GET", "POST"])
@login_required
def new_booking(resource_id):
    resource = get_resource(resource_id)
    if not resource or resource.status != "published":
        flash("Resource not available for booking", "warning")
        return redirect(url_for("resources.list_resources"))

    form = BookingRequestForm()
    if form.validate_on_submit():
        recurrence_plan = form.recurrence_plan()
        recurrence_rule = None
        if recurrence_plan:
            freq = recurrence_plan["frequency"].upper()
            recurrence_rule = f"FREQ={freq};COUNT={recurrence_plan['count']}"

        bookings, status = create_booking_with_workflow(
            resource,
            current_user.user_id,
            form.start_time.data,
            form.end_time.data,
            recurrence_rule=recurrence_rule,
            recurrence_plan=recurrence_plan,
        )
        if bookings is None and status == "conflict":
            # Check if user wants to join waitlist
            join_waitlist = request.form.get("join_waitlist") == "true"
            if join_waitlist:
                add_to_waitlist(resource, current_user.user_id, form.start_time.data, form.end_time.data)
                flash("You've been added to the waitlist. We'll notify you if a spot opens up.", "info")
                return redirect(url_for("bookings.my_bookings"))
            flash("Selected time overlaps with an existing booking. You can join the waitlist if available.", "warning")
            return redirect(request.url)
        
        # Success messages with email confirmation
        if bookings and len(bookings) > 0:
            booking = bookings[0]
            # Send email confirmation notification
            from ..services.notification_service import send_booking_notification
            if status == "approved":
                send_booking_notification(
                    booking,
                    subject=f"Booking Confirmed: {resource.title}",
                    body=f"Your booking for {resource.title} on {booking.start_time.strftime('%B %d, %Y at %I:%M %p')} has been confirmed.\n\n"
                         f"Location: {resource.location}\n"
                         f"Duration: {booking.start_time.strftime('%I:%M %p')} - {booking.end_time.strftime('%I:%M %p')}\n\n"
                         f"Thank you for using MyCampus!"
                )
                flash(
                    f"✅ Booking confirmed! {resource.title} is reserved for you on {booking.start_time.strftime('%B %d, %Y at %I:%M %p')}. "
                    f"A confirmation email has been sent to your email address. "
                    f"You can view it in <a href='{url_for('bookings.my_bookings')}' class='alert-link'>My Bookings</a>.",
                    "success"
                )
            else:
                send_booking_notification(
                    booking,
                    subject=f"Booking Request Submitted: {resource.title}",
                    body=f"Your booking request for {resource.title} on {booking.start_time.strftime('%B %d, %Y at %I:%M %p')} has been submitted and is pending approval.\n\n"
                         f"You will receive another email once your request is reviewed.\n\n"
                         f"Thank you for using MyCampus!"
                )
                flash(
                    f"📋 Booking request submitted! Your request for {resource.title} on {booking.start_time.strftime('%B %d, %Y at %I:%M %p')} is pending approval. "
                    f"A confirmation email has been sent to your email address. "
                    f"You'll be notified once it's reviewed. <a href='{url_for('bookings.my_bookings')}' class='alert-link'>View My Bookings</a>",
                    "success"
                )
        return redirect(url_for("bookings.my_bookings"))

    # Pre-fill default start time from queryparam or next hour
    if request.method == "GET":
        default_start = request.args.get("start_time")
        start_dt = None
        if default_start:
            try:
                start_dt = datetime.fromisoformat(default_start)
            except ValueError:
                start_dt = None
        if not start_dt:
            start_dt = (datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
        form.start_time.data = start_dt
        form.end_time.data = start_dt + timedelta(hours=1)

    # show upcoming bookings for THIS USER only (for context)
    from ..data_access.bookings_dal import get_bookings_for_user
    user_bookings = get_bookings_for_user(current_user.user_id)
    upcoming = [b for b in user_bookings if b.resource_id == resource.resource_id and b.start_time >= datetime.utcnow()]
    upcoming.sort(key=lambda b: b.start_time)
    
    # Check if requested time slot is available (for waitlist option)
    is_available = True
    if form.start_time.data and form.end_time.data:
        is_available = can_book(resource.resource_id, form.start_time.data, form.end_time.data)
    
    # Get user's waitlist entries for this resource
    from ..data_access.waitlist_dal import get_waitlist_entries_for_resource
    user_waitlist_entries = []
    if form.start_time.data and form.end_time.data:
        all_waitlist = get_waitlist_entries_for_resource(
            resource.resource_id, 
            form.start_time.data, 
            form.end_time.data
        )
        user_waitlist_entries = [w for w in all_waitlist if w.user_id == current_user.user_id]
    
    return render_template(
        "bookings/new_booking.html",
        resource=resource,
        form=form,
        upcoming=upcoming[:5],
        is_available=is_available,
        user_waitlist_entries=user_waitlist_entries,
    )

@bookings_bp.get("/my")
@login_required
def my_bookings():
    bookings = get_bookings_for_user(current_user.user_id)
    now = datetime.utcnow()
    reviewable_ids = {
        b.booking_id
        for b in bookings
        if b.status in ("approved", "completed") and b.end_time <= now and b.review is None
    }
    
    # Get user's waitlist entries
    from ..models.waitlist import Waitlist
    waitlist_entries = Waitlist.query.filter_by(
        user_id=current_user.user_id,
        promoted_to_booking_id=None
    ).order_by(Waitlist.requested_start.asc()).all()
    
    return render_template(
        "bookings/my_bookings.html", 
        bookings=bookings, 
        reviewable_ids=reviewable_ids,
        waitlist_entries=waitlist_entries
    )

@bookings_bp.get("/review")
@login_required
def review_queue():
    """Review queue for resource owners, staff, and admins."""
    # Allow resource owners (any role) to review bookings for their resources
    # Also allow staff/admin to review all bookings
    if current_user.role not in ("admin", "staff"):
        # Check if user owns any resources
        from ..models.resource import Resource
        owned_resources = Resource.query.filter_by(owner_id=current_user.user_id).count()
        if owned_resources == 0:
            flash("You don't have any resources to manage.", "info")
            return redirect(url_for("home"))
    
    pending = get_pending_bookings_for_review(current_user)
    return render_template("bookings/manage.html", pending=pending)

@bookings_bp.post("/<int:booking_id>/status")
@login_required
def update_status(booking_id):
    booking = get_booking(booking_id)
    if not booking:
        flash("Booking not found", "warning")
        return redirect(url_for("bookings.review_queue"))
    resource = booking.resource
    
    # Check permissions: admin can approve any, others can only approve their own resources
    if current_user.role != "admin" and resource.owner_id != current_user.user_id:
        flash("You don't have permission to manage this booking.", "danger")
        return redirect(url_for("bookings.review_queue"))
    
    status = request.form.get("status")
    if status not in {"approved", "rejected", "cancelled"}:
        flash("Invalid status.", "danger")
        return redirect(url_for("bookings.review_queue"))
    update_booking_status(booking, status)
    send_booking_notification(
        booking,
        subject=f"Booking {status.title()}",
        body=f"Your booking for {resource.title} on {booking.start_time:%b %d, %Y %I:%M %p} is now {status}.",
    )
    
    # If booking was cancelled or rejected, check for waitlist promotion
    if status in ("cancelled", "rejected"):
        promoted = check_and_promote_waitlist(
            resource.resource_id,
            booking.start_time,
            booking.end_time
        )
        if promoted:
            flash(f"Booking {status}. A waitlist user has been automatically promoted.", "success")
        else:
            flash(f"Booking {status}.", "success")
    else:
        flash(f"Booking {status}.", "success")
    
    return redirect(url_for("bookings.review_queue"))


@bookings_bp.get("/ical/my")
@login_required
def ical_export_my():
    """Export user's bookings as iCal."""
    bookings = get_bookings_for_user(current_user.user_id)
    ical_content = generate_ical_for_bookings(bookings, title=f"{current_user.name}'s Bookings")
    
    from flask import Response
    response = Response(ical_content, mimetype="text/calendar")
    response.headers["Content-Disposition"] = f"attachment; filename=my_bookings.ics"
    return response


@bookings_bp.get("/api/resource/<int:resource_id>/availability")
@login_required
def get_availability_slots(resource_id):
    """Get availability slots for a resource for a given date range."""
    try:
        from datetime import datetime, timedelta, time as dt_time
        from ..data_access.bookings_dal import overlapping_bookings_for_resource
        
        resource = get_resource(resource_id)
        if not resource:
            return jsonify({"error": "Resource not found"}), 404
        
        # Get date range from query params (default to next 7 days)
        date_str = request.args.get("date")
        try:
            days = int(request.args.get("days", 7))
        except (ValueError, TypeError):
            days = 7
        
        if date_str:
            try:
                start_date = datetime.fromisoformat(date_str).date()
            except (ValueError, AttributeError):
                start_date = datetime.utcnow().date()
        else:
            start_date = datetime.utcnow().date()
        
        # Generate hourly slots for each day (8 AM to 9 PM)
        slots = []
        now = datetime.utcnow()
        
        for day_offset in range(days):
            current_date = start_date + timedelta(days=day_offset)
            
            for hour in range(8, 22):  # 8 AM to 9 PM
                try:
                    slot_start = datetime.combine(current_date, dt_time(hour=hour, minute=0))
                    slot_end = slot_start + timedelta(hours=1)
                    
                    # Check if slot is in the past
                    if slot_start < now:
                        status = "past"
                        booked_by = None
                    else:
                        # Check for overlapping bookings
                        try:
                            overlaps = overlapping_bookings_for_resource(resource_id, slot_start, slot_end)
                            if overlaps:
                                status = "taken"
                                booking = overlaps[0]
                                booked_by = booking.requester.name if booking.requester else "Unknown"
                            else:
                                # Check for waitlist entries
                                try:
                                    waitlist_entries = get_waitlist_entries_for_resource(resource_id, slot_start, slot_end)
                                    user_on_waitlist = any(w.user_id == current_user.user_id for w in waitlist_entries)
                                    if waitlist_entries:
                                        status = "waitlist" if not user_on_waitlist else "waitlist_me"
                                    else:
                                        status = "available"
                                except Exception as e:
                                    # If waitlist check fails, just mark as available
                                    status = "available"
                                booked_by = None
                        except Exception as e:
                            # If booking check fails, mark as available
                            status = "available"
                            booked_by = None
                    
                    slots.append({
                        "start": slot_start.isoformat(),
                        "end": slot_end.isoformat(),
                        "status": status,
                        "booked_by": booked_by,
                    })
                except Exception as e:
                    # Skip this slot if there's an error
                    continue
        
        return jsonify({
            "resource_id": resource_id,
            "start_date": start_date.isoformat(),
            "days": days,
            "slots": slots
        })
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        current_app.logger.error(f"Error in get_availability_slots: {str(e)}\n{error_trace}")
        return jsonify({"error": f"Failed to load availability: {str(e)}"}), 500


@bookings_bp.post("/resource/<int:resource_id>/waitlist")
@login_required
def join_waitlist(resource_id):
    """Add user to waitlist for a resource."""
    resource = get_resource(resource_id)
    if not resource or resource.status != "published":
        flash("Resource not available", "warning")
        return redirect(url_for("resources.list_resources"))
    
    start_str = request.form.get("start_time")
    end_str = request.form.get("end_time")
    
    if not start_str or not end_str:
        flash("Start and end times are required", "warning")
        return redirect(url_for("bookings.new_booking", resource_id=resource_id))
    
    try:
        start_time = datetime.fromisoformat(start_str)
        end_time = datetime.fromisoformat(end_str)
    except ValueError:
        flash("Invalid date format", "warning")
        return redirect(url_for("bookings.new_booking", resource_id=resource_id))
    
    # Check if already on waitlist
    existing = get_waitlist_entries_for_resource(resource_id, start_time, end_time)
    if any(w.user_id == current_user.user_id for w in existing):
        flash("You're already on the waitlist for this time slot", "info")
        return redirect(url_for("bookings.my_bookings"))
    
    add_to_waitlist(resource, current_user.user_id, start_time, end_time)
    flash(f"You've been added to the waitlist for {resource.title}. We'll notify you if a spot opens up!", "success")
    return redirect(url_for("bookings.my_bookings"))


@bookings_bp.post("/waitlist/<int:waitlist_id>/remove")
@login_required
def remove_from_waitlist(waitlist_id):
    """Remove user from waitlist."""
    from ..models.waitlist import Waitlist
    
    entry = Waitlist.query.get(waitlist_id)
    if not entry:
        flash("Waitlist entry not found", "warning")
        return redirect(url_for("bookings.my_bookings"))
    
    if entry.user_id != current_user.user_id:
        flash("You can only remove your own waitlist entries", "warning")
        return redirect(url_for("bookings.my_bookings"))
    
    delete_waitlist_entry(entry)
    flash("You've been removed from the waitlist", "success")
    return redirect(url_for("bookings.my_bookings"))

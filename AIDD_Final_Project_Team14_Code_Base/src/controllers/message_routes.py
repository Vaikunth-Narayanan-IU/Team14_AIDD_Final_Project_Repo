from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from sqlalchemy import case, and_
from ..extensions import db
from ..models.booking import Booking
from ..models.message import Message
from ..models.resource import Resource
from ..models.user import User
from ..forms.message_forms import MessageForm
from ..services.notification_service import send_message_notification

message_bp = Blueprint("messages", __name__, template_folder="../views/messages")


def _fetch_messages(booking_id):
    return (
        Message.query.filter_by(booking_id=booking_id)
        .order_by(Message.created_at.asc())
        .all()
    )


def _fetch_direct_messages(user1_id, user2_id, resource_id=None):
    """Fetch messages between two users, optionally filtered by resource."""
    query = Message.query.filter(
        ((Message.sender_id == user1_id) & (Message.recipient_id == user2_id)) |
        ((Message.sender_id == user2_id) & (Message.recipient_id == user1_id))
    )
    if resource_id:
        # Filter by resource_id directly (new field) or through booking
        query = query.filter(
            (Message.resource_id == resource_id) |
            (Message.booking_id.in_(
                db.session.query(Booking.booking_id).filter_by(resource_id=resource_id)
            ))
        )
    return query.order_by(Message.created_at.asc()).all()


@message_bp.route("/booking/<int:booking_id>", methods=["GET", "POST"])
@login_required
def booking_thread(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    # Ensure only requester or resource owner/admin can see this thread
    if (
        booking.requester != current_user
        and booking.resource.owner != current_user
        and current_user.role != "admin"
    ):
        flash("You do not have access to this conversation", "danger")
        return redirect(url_for("home"))

    if request.args.get("format") == "json":
        messages = _fetch_messages(booking_id)
        return jsonify(
            [
                {
                    "id": m.message_id,
                    "sender": m.sender.name,
                    "body": m.body,
                    "timestamp": m.created_at.isoformat(),
                    "is_self": m.sender_id == current_user.user_id,
                }
                for m in messages
            ]
        )

    form = MessageForm()
    if form.validate_on_submit():
        recipient = (
            booking.resource.owner
            if current_user.user_id == booking.user_id
            else booking.requester
        )
        message = Message(
            booking_id=booking_id,
            sender_id=current_user.user_id,
            recipient_id=recipient.user_id,
            body=form.body.data.strip(),
        )
        db.session.add(message)
        db.session.commit()
        send_message_notification(message, recipient)
        flash("Message sent", "success")
        return redirect(url_for("messages.booking_thread", booking_id=booking_id))

    messages = _fetch_messages(booking_id)
    return render_template(
        "messages/thread.html",
        booking=booking,
        messages=messages,
        form=form,
    )


@message_bp.route("/resource/<int:resource_id>/owner", methods=["GET", "POST"])
@login_required
def resource_owner_chat(resource_id):
    """Real-time chat with resource owner."""
    resource = Resource.query.get_or_404(resource_id)
    
    if not resource.owner_id:
        flash("This resource has no owner to message.", "warning")
        return redirect(url_for("resources.resource_detail", resource_id=resource_id))
    
    owner = User.query.get(resource.owner_id)
    
    if not owner:
        flash("This resource has no owner to message.", "warning")
        return redirect(url_for("resources.resource_detail", resource_id=resource_id))
    
    # Check if user is the owner
    if current_user.user_id == owner.user_id:
        flash("⚠️ You are the owner of this resource. You cannot message yourself.", "warning")
        return redirect(url_for("resources.resource_detail", resource_id=resource_id))
    
    # Get or create a booking for this conversation context
    # Use the most recent booking if exists, otherwise create a placeholder conversation
    booking = Booking.query.filter_by(
        resource_id=resource_id,
        user_id=current_user.user_id
    ).order_by(Booking.created_at.desc()).first()
    
    # If no booking exists, we'll still allow messaging but without booking context
    # For now, we'll require a booking - but we can make booking_id nullable later if needed
    
    if request.args.get("format") == "json":
        # Fetch direct messages between user and owner for this resource
        messages = _fetch_direct_messages(current_user.user_id, owner.user_id, resource_id)
        
        # Also include booking messages if booking exists
        if booking:
            booking_messages = _fetch_messages(booking.booking_id)
            # Combine and deduplicate
            all_message_ids = {m.message_id for m in messages}
            for bm in booking_messages:
                if bm.message_id not in all_message_ids:
                    messages.append(bm)
            messages.sort(key=lambda m: m.created_at)
        
        return jsonify(
            [
                {
                    "id": m.message_id,
                    "sender": m.sender.name if m.sender else "Unknown",
                    "sender_id": m.sender_id,
                    "body": m.body,
                    "timestamp": m.created_at.isoformat(),
                    "is_self": m.sender_id == current_user.user_id,
                }
                for m in messages
            ]
        )
    
    form = MessageForm()
    
    # Handle form submission
    if request.method == "POST":
        # Log form data for debugging
        current_app.logger.info(f"POST request - Form data keys: {list(request.form.keys())}")
        current_app.logger.info(f"Body field value: '{request.form.get('body', 'NOT FOUND')}'")
        current_app.logger.info(f"Body field length: {len(request.form.get('body', ''))}")
        current_app.logger.info(f"CSRF token present: {'csrf_token' in request.form}")
        
        # Populate form with request data
        form.process(formdata=request.form)
        
        # Check if form is valid
        if not form.validate():
            # Form validation failed - return errors
            errors = {}
            for field, field_errors in form.errors.items():
                errors[field] = field_errors[0] if field_errors else "Invalid input"
            
            current_app.logger.warning(f"Form validation failed: {errors}")
            current_app.logger.warning(f"Form data received: {dict(request.form)}")
            
            if request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({
                    "success": False, 
                    "error": "Validation failed",
                    "errors": errors
                }), 400
            
            # Flash form errors
            for field, field_errors in form.errors.items():
                for error in field_errors:
                    flash(f"{field}: {error}", "danger")
            return redirect(url_for("messages.resource_owner_chat", resource_id=resource_id))
        
        # Form is valid, process the message
        try:
            # Create message with resource_id (no booking required)
            body = form.body.data.strip() if form.body.data else ""
            if not body:
                error_msg = "Message body cannot be empty"
                if request.is_json or request.headers.get('Accept') == 'application/json':
                    return jsonify({"success": False, "error": error_msg}), 400
                flash(error_msg, "danger")
                return redirect(url_for("messages.resource_owner_chat", resource_id=resource_id))
            
            message = Message(
                booking_id=booking.booking_id if booking else None,
                resource_id=resource_id,
                sender_id=current_user.user_id,
                recipient_id=owner.user_id,
                body=body,
            )
            db.session.add(message)
            db.session.commit()
            send_message_notification(message, owner)
            # Return JSON for AJAX requests
            if request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({"success": True, "message_id": message.message_id})
            flash("Message sent", "success")
            return redirect(url_for("messages.resource_owner_chat", resource_id=resource_id))
        except Exception as e:
            db.session.rollback()
            error_msg = str(e)
            current_app.logger.error(f"Error sending message: {error_msg}", exc_info=True)
            if request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({"success": False, "error": f"Failed to send message: {error_msg}"}), 400
            flash(f"Failed to send message: {error_msg}", "danger")
            return redirect(url_for("messages.resource_owner_chat", resource_id=resource_id))
    
    # Fetch messages (direct messages for this resource)
    messages = _fetch_direct_messages(current_user.user_id, owner.user_id, resource_id)
    
    # Also include booking messages if booking exists
    if booking:
        booking_messages = _fetch_messages(booking.booking_id)
        # Combine and deduplicate
        all_message_ids = {m.message_id for m in messages}
        for bm in booking_messages:
            if bm.message_id not in all_message_ids:
                messages.append(bm)
        messages.sort(key=lambda m: m.created_at)
    
    return render_template(
        "messages/realtime_chat.html",
        resource=resource,
        owner=owner,
        booking=booking,
        messages=messages,
        form=form,
    )


@message_bp.route("/inbox", methods=["GET"])
@login_required
def inbox():
    """Show all conversations for the current user."""
    from sqlalchemy import or_
    
    # Get all messages where user is sender or recipient
    # Use distinct to avoid duplicates when joining
    from sqlalchemy import distinct
    all_messages = Message.query.filter(
        or_(
            Message.sender_id == current_user.user_id,
            Message.recipient_id == current_user.user_id
        )
    ).order_by(Message.created_at.desc()).all()
    
    # Group by other user
    conversations = {}
    for msg in all_messages:
        other_user_id = msg.recipient_id if msg.sender_id == current_user.user_id else msg.sender_id
        if other_user_id not in conversations:
            other_user = User.query.get(other_user_id)
            if not other_user:
                continue
            conversations[other_user_id] = {
                'user': other_user,
                'last_message': msg,
                'last_message_time': msg.created_at,
                'unread_count': 0,
                'resource': msg.resource if msg.resource else None,
            }
        else:
            # Update if this is a newer message
            if msg.created_at > conversations[other_user_id]['last_message_time']:
                conversations[other_user_id]['last_message'] = msg
                conversations[other_user_id]['last_message_time'] = msg.created_at
                conversations[other_user_id]['resource'] = msg.resource if msg.resource else None
        
        # Count unread (messages sent to current user that aren't read)
        if msg.recipient_id == current_user.user_id and not msg.read_at:
            conversations[other_user_id]['unread_count'] += 1
    
    # Sort by last message time
    conversations_list = sorted(conversations.values(), key=lambda x: x['last_message_time'], reverse=True)
    
    return render_template("messages/inbox.html", conversations=conversations_list)


@message_bp.route("/conversation/<int:other_user_id>", methods=["GET", "POST"])
@login_required
def direct_conversation(other_user_id):
    """Direct conversation with another user."""
    other_user = User.query.get_or_404(other_user_id)
    
    if other_user_id == current_user.user_id:
        flash("You cannot message yourself.", "warning")
        return redirect(url_for("messages.inbox"))
    
    form = MessageForm()
    
    # Handle form submission
    if request.method == "POST":
        # Log form data for debugging
        current_app.logger.info(f"POST request - Form data keys: {list(request.form.keys())}")
        current_app.logger.info(f"Body field value: '{request.form.get('body', 'NOT FOUND')}'")
        current_app.logger.info(f"Body field length: {len(request.form.get('body', ''))}")
        current_app.logger.info(f"CSRF token present: {'csrf_token' in request.form}")
        
        # Populate form with request data
        form.process(formdata=request.form)
        
        # Check if form is valid
        if not form.validate():
            # Form validation failed - return errors
            errors = {}
            for field, field_errors in form.errors.items():
                errors[field] = field_errors[0] if field_errors else "Invalid input"
            
            current_app.logger.warning(f"Form validation failed: {errors}")
            current_app.logger.warning(f"Form data received: {dict(request.form)}")
            
            if request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({
                    "success": False, 
                    "error": "Validation failed",
                    "errors": errors
                }), 400
            
            # Flash form errors
            for field, field_errors in form.errors.items():
                for error in field_errors:
                    flash(f"{field}: {error}", "danger")
            return redirect(url_for("messages.direct_conversation", other_user_id=other_user_id))
        
        # Form is valid, process the message
        try:
            # Get resource_id from query params if provided
            resource_id = request.form.get("resource_id", type=int)
            
            # Validate message body
            body = form.body.data.strip() if form.body.data else ""
            if not body:
                error_msg = "Message body cannot be empty"
                if request.is_json or request.headers.get('Accept') == 'application/json':
                    return jsonify({"success": False, "error": error_msg}), 400
                flash(error_msg, "danger")
                return redirect(url_for("messages.direct_conversation", other_user_id=other_user_id))
            
            message = Message(
                booking_id=None,
                resource_id=resource_id,
                sender_id=current_user.user_id,
                recipient_id=other_user_id,
                body=body,
            )
            db.session.add(message)
            db.session.commit()
            send_message_notification(message, other_user)
            
            if request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({"success": True, "message_id": message.message_id})
            flash("Message sent", "success")
            return redirect(url_for("messages.direct_conversation", other_user_id=other_user_id))
        except Exception as e:
            db.session.rollback()
            error_msg = str(e)
            current_app.logger.error(f"Error sending message: {error_msg}", exc_info=True)
            if request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({"success": False, "error": f"Failed to send message: {error_msg}"}), 400
            flash(f"Failed to send message: {error_msg}", "danger")
            return redirect(url_for("messages.direct_conversation", other_user_id=other_user_id))
    
    # Fetch all messages between these two users
    messages = _fetch_direct_messages(current_user.user_id, other_user_id)
    
    # Mark messages as read
    for msg in messages:
        if msg.recipient_id == current_user.user_id and not msg.read_at:
            msg.read_at = datetime.utcnow()
    db.session.commit()
    
    if request.args.get("format") == "json":
        return jsonify(
            [
                {
                    "id": m.message_id,
                    "sender": m.sender.name if m.sender else "Unknown",
                    "sender_id": m.sender_id,
                    "body": m.body,
                    "timestamp": m.created_at.isoformat(),
                    "is_self": m.sender_id == current_user.user_id,
                }
                for m in messages
            ]
        )
    
    return render_template(
        "messages/realtime_chat.html",
        resource=None,
        owner=other_user,
        booking=None,
        messages=messages,
        form=form,
    )


@message_bp.route("/api/unread-count", methods=["GET"])
@login_required
def unread_count():
    """Get count of unread messages for current user."""
    unread = Message.query.filter_by(
        recipient_id=current_user.user_id,
        read_at=None
    ).count()
    return jsonify({"unread_count": unread})

from flask import current_app
from flask_mail import Message

from ..extensions import mail


def _send_mail(recipient: str, subject: str, body: str):
    if not recipient:
        return
    try:
        msg = Message(subject=subject, recipients=[recipient], body=body)
        mail.send(msg)
    except Exception as exc:
        current_app.logger.warning("Mail send failed (%s): %s", recipient, exc)


def _log_notification(recipient: str, subject: str, body: str):
    current_app.logger.info("Notify %s: %s - %s", recipient, subject, body)


def _dispatch(recipient: str, subject: str, body: str):
    if current_app.config.get("MAIL_SERVER"):
        _send_mail(recipient, subject, body)
    else:
        _log_notification(recipient, subject, body)


def send_booking_notification(booking, subject: str, body: str):
    """Send or simulate a booking notification."""
    # Get user email from booking
    from ..models.user import User
    user = User.query.get(booking.user_id)
    recipient = user.email if user else None
    _dispatch(recipient, subject, body)


def send_message_notification(message, recipient):
    """Notify recipients about a new message."""
    recipient_email = getattr(recipient, "email", None)
    sender_name = message.sender.name if message.sender else "Someone"
    
    # Get resource title if available
    if message.resource:
        resource_title = message.resource.title
    elif message.booking and message.booking.resource:
        resource_title = message.booking.resource.title
    else:
        resource_title = "a resource"
    
    subject = f"New message from {sender_name} about {resource_title}"
    body = f"{sender_name} wrote:\n\n{message.body}\n\nReply at: {current_app.config.get('SERVER_NAME', 'MyCampus')}/messages"
    _dispatch(recipient_email, subject, body)

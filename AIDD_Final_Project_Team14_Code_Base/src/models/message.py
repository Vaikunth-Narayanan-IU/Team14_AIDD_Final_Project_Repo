from datetime import datetime
from ..extensions import db

class Message(db.Model):
    __tablename__ = "messages"

    message_id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id"), nullable=True)  # Nullable for direct messaging
    resource_id = db.Column(db.Integer, db.ForeignKey("resources.resource_id"), nullable=True)  # For resource owner chats
    sender_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime, nullable=True)  # Track when message was read
    
    # Relationships
    # Note: booking backref is defined in Booking model
    sender = db.relationship("User", foreign_keys=[sender_id], lazy="joined", overlaps="messages_sent")
    recipient = db.relationship("User", foreign_keys=[recipient_id], lazy="joined", overlaps="messages_received")
    resource = db.relationship("Resource", foreign_keys=[resource_id], lazy="joined")

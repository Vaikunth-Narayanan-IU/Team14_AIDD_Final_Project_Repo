"""
Waitlist Model

Tracks users waiting for resources that are fully booked.
"""
from datetime import datetime
from ..extensions import db


class Waitlist(db.Model):
    __tablename__ = "waitlist"

    waitlist_id = db.Column(db.Integer, primary_key=True)
    resource_id = db.Column(db.Integer, db.ForeignKey("resources.resource_id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    requested_start = db.Column(db.DateTime, nullable=False)
    requested_end = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    notified_at = db.Column(db.DateTime, nullable=True)
    promoted_to_booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id"), nullable=True)

    # Relationships
    resource = db.relationship("Resource", backref="waitlist_entries")
    user = db.relationship("User", backref="waitlist_entries")
    promoted_booking = db.relationship("Booking", foreign_keys=[promoted_to_booking_id])


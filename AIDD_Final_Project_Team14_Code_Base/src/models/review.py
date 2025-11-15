from datetime import datetime
from ..extensions import db

class Review(db.Model):
    __tablename__ = "reviews"

    review_id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.booking_id"), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey("resources.resource_id"), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5
    comment = db.Column(db.Text)
    host_id = db.Column(db.Integer, db.ForeignKey("users.user_id"))
    host_rating = db.Column(db.Integer)  # 1-5 for host experience
    host_comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

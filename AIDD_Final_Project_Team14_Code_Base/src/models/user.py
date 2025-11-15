from datetime import datetime
from flask_login import UserMixin
from ..extensions import db

class User(db.Model, UserMixin):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # student, staff, admin
    profile_image = db.Column(db.String(255))
    department = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    resources = db.relationship("Resource", backref="owner", lazy=True)
    bookings = db.relationship("Booking", backref="requester", lazy=True)
    messages_sent = db.relationship("Message",
                                    foreign_keys="Message.sender_id",
                                    lazy=True)
    messages_received = db.relationship("Message",
                                        foreign_keys="Message.recipient_id",
                                        lazy=True)
    reviews = db.relationship(
        "Review",
        foreign_keys="Review.reviewer_id",
        backref="reviewer",
        lazy=True,
    )
    host_feedback = db.relationship(
        "Review",
        foreign_keys="Review.host_id",
        backref="host_profile",
        lazy=True,
    )

    def get_id(self):
        return str(self.user_id)

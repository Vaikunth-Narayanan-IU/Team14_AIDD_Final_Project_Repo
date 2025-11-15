from datetime import datetime
from ..extensions import db
from ..models.booking import Booking
from ..models.resource import Resource

def create_booking(**kwargs):
    booking = Booking(**kwargs)
    db.session.add(booking)
    db.session.commit()
    return booking

def get_booking(booking_id: int):
    return Booking.query.get(booking_id)

def get_bookings_for_user(user_id: int):
    return Booking.query.filter_by(user_id=user_id).order_by(Booking.start_time.desc()).all()

def overlapping_bookings_for_resource(resource_id: int, start: datetime, end: datetime):
    return Booking.query.filter(
        Booking.resource_id == resource_id,
        Booking.status.in_(["pending", "approved"]),
        Booking.start_time < end,
        Booking.end_time > start,
    ).all()

def get_pending_bookings_for_review(reviewer):
    """Get pending bookings that the reviewer can approve.
    - Admins can see all pending bookings
    - Staff/Resource owners can see bookings for their resources
    """
    query = Booking.query.join(Resource).filter(Booking.status == "pending")
    if reviewer.role == "admin":
        # Admins can see all pending bookings
        pass
    else:
        # Staff and resource owners can only see bookings for their resources
        query = query.filter(Resource.owner_id == reviewer.user_id)
    return query.order_by(Booking.start_time.asc()).all()

def update_booking_status(booking: Booking, status: str):
    booking.status = status
    db.session.commit()
    return booking

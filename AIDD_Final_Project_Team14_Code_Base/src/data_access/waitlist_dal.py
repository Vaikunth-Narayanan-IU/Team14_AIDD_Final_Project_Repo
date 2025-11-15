"""
Waitlist Data Access Layer

CRUD operations for waitlist entries.
"""
from datetime import datetime
from ..extensions import db
from ..models.waitlist import Waitlist
from ..models.booking import Booking


def create_waitlist_entry(resource_id: int, user_id: int, start: datetime, end: datetime):
    """Add a user to the waitlist for a resource and time window."""
    entry = Waitlist(
        resource_id=resource_id,
        user_id=user_id,
        requested_start=start,
        requested_end=end,
    )
    db.session.add(entry)
    db.session.commit()
    return entry


def get_waitlist_entries_for_resource(resource_id: int, start: datetime, end: datetime):
    """Get waitlist entries for a resource that overlap with the given time window."""
    return Waitlist.query.filter(
        Waitlist.resource_id == resource_id,
        Waitlist.promoted_to_booking_id.is_(None),  # Not yet promoted
        Waitlist.requested_start < end,
        Waitlist.requested_end > start,
    ).order_by(Waitlist.created_at.asc()).all()


def get_next_waitlist_entry(resource_id: int, start: datetime, end: datetime):
    """Get the next waitlist entry (oldest first) for promotion."""
    entries = get_waitlist_entries_for_resource(resource_id, start, end)
    return entries[0] if entries else None


def mark_waitlist_promoted(entry: Waitlist, booking_id: int):
    """Mark a waitlist entry as promoted to a booking."""
    entry.promoted_to_booking_id = booking_id
    entry.notified_at = datetime.utcnow()
    db.session.commit()
    return entry


def delete_waitlist_entry(entry: Waitlist):
    """Remove a waitlist entry."""
    db.session.delete(entry)
    db.session.commit()


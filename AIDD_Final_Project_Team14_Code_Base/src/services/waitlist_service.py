"""
Waitlist Service

Business logic for waitlist management and automatic promotion.
"""
from datetime import datetime
from ..data_access.waitlist_dal import (
    create_waitlist_entry,
    get_next_waitlist_entry,
    mark_waitlist_promoted,
)
from ..data_access.bookings_dal import overlapping_bookings_for_resource
from ..services.booking_service import create_booking_with_workflow
from ..services.notification_service import send_booking_notification
from ..models.resource import Resource


def add_to_waitlist(resource: Resource, user_id: int, start: datetime, end: datetime):
    """Add a user to the waitlist for a resource."""
    entry = create_waitlist_entry(resource.resource_id, user_id, start, end)
    return entry


def check_and_promote_waitlist(resource_id: int, start: datetime, end: datetime):
    """
    Check if any waitlist entries can be promoted after a booking cancellation.
    
    This should be called when a booking is cancelled or rejected.
    """
    # Check if the time slot is now available
    overlaps = overlapping_bookings_for_resource(resource_id, start, end)
    if overlaps:
        return None  # Still booked
    
    # Get the next waitlist entry
    entry = get_next_waitlist_entry(resource_id, start, end)
    if not entry:
        return None  # No one waiting
    
    # Try to create a booking for the waitlist user
    resource = entry.resource
    bookings, status = create_booking_with_workflow(
        resource,
        entry.user_id,
        entry.requested_start,
        entry.requested_end,
        recurrence_rule=None,
        recurrence_plan=None,
    )
    
    if bookings and len(bookings) > 0:
        # Mark waitlist entry as promoted
        mark_waitlist_promoted(entry, bookings[0].booking_id)
        
        # Notify the user
        send_booking_notification(
            bookings[0],
            subject="Waitlist Promotion: Booking Available",
            body=f"Great news! A spot opened up for {resource.title} on {entry.requested_start:%b %d, %Y %I:%M %p}. Your booking has been {status}.",
        )
        
        return bookings[0]
    
    return None


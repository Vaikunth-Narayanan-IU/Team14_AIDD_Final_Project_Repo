from datetime import datetime
from flask import current_app
from ..data_access.bookings_dal import overlapping_bookings_for_resource, create_booking
from ..models.resource import Resource
from ..models.user import User
from .notification_service import send_booking_notification

def can_book(resource_id: int, start: datetime, end: datetime) -> bool:
    if start >= end:
        return False
    overlaps = overlapping_bookings_for_resource(resource_id, start, end)
    return len(overlaps) == 0

def _build_slots(start: datetime, end: datetime, recurrence_plan):
    slots = [(start, end)]
    if not recurrence_plan:
        return slots
    delta = recurrence_plan["delta"]
    count = recurrence_plan["count"]
    for i in range(1, count):
        slots.append((start + delta * i, end + delta * i))
    return slots

def create_booking_with_workflow(resource: Resource, user_id: int,
                                 start: datetime, end: datetime,
                                 recurrence_rule: str | None = None,
                                 recurrence_plan: dict | None = None):
    """Creates booking(s) and sets status based on resource restrictions and user role.
    
    Approval rules:
    - Students booking restricted resources require approval
    - Staff and admin bookings are auto-approved regardless of resource restrictions
    - Non-restricted resources are auto-approved for all users
    """
    slots = _build_slots(start, end, recurrence_plan)
    for slot_start, slot_end in slots:
        if not can_book(resource.resource_id, slot_start, slot_end):
            return None, "conflict"

    # Get user to check their role
    user = User.query.get(user_id)
    user_role = user.role if user else "student"  # Default to student if user not found
    
    # Only students need approval for restricted resources
    # Staff and admin are auto-approved regardless of restrictions
    if user_role == "student" and resource.is_restricted:
        requires_approval = True
        status = "pending"
    else:
        # Auto-approve for staff, admin, or non-restricted resources
        requires_approval = False
        status = "approved"

    created = []
    for slot_start, slot_end in slots:
        booking = create_booking(
            resource_id=resource.resource_id,
            user_id=user_id,
            start_time=slot_start,
            end_time=slot_end,
            status=status,
            recurrence_rule=recurrence_rule,
        )
        created.append(booking)
        
        # Notify the requester
        send_booking_notification(
            booking,
            subject=f"Booking {booking.status.title()}",
            body=f"Your booking for {resource.title} on {slot_start:%b %d, %Y %I:%M %p} is {booking.status}.",
        )
        
        # If pending (student booking restricted resource), notify the resource owner
        if status == "pending" and resource.owner_id:
            owner = User.query.get(resource.owner_id)
            requester = User.query.get(user_id)
            if owner:
                from .notification_service import _dispatch
                requester_name = requester.name if requester else "A user"
                _dispatch(
                    owner.email if owner else None,
                    subject=f"New Booking Request: {resource.title}",
                    body=f"A new booking request has been submitted by {requester_name} for {resource.title} on {slot_start:%b %d, %Y %I:%M %p}.\n\n"
                         f"Please review and approve or reject this request in your booking management panel."
                )
        
        current_app.logger.info("Booking created %s with status %s", booking.booking_id, booking.status)

    return created, status

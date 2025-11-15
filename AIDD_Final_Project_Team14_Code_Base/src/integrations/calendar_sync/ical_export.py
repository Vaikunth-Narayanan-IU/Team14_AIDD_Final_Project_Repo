"""
iCal Export Service

Generates iCalendar (.ics) files for bookings and resources.
"""
from datetime import datetime
from typing import List
from ...models.booking import Booking
from ...models.resource import Resource


def generate_ical_for_bookings(bookings: List[Booking], title: str = "My Bookings") -> str:
    """
    Generate iCal content for a list of bookings.
    
    Args:
        bookings: List of Booking objects
        title: Calendar title
    
    Returns:
        iCal formatted string
    """
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//IU Campus Resource Hub//EN",
        f"X-WR-CALNAME:{title}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    
    for booking in bookings:
        if booking.status not in ("approved", "pending"):
            continue  # Only include active bookings
        
        # Format dates in UTC (iCal format)
        dtstart = booking.start_time.strftime("%Y%m%dT%H%M%S")
        dtend = booking.end_time.strftime("%Y%m%dT%H%M%S")
        dtstamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        
        # Create UID
        uid = f"booking-{booking.booking_id}@iucampushub.edu"
        
        # Summary and description
        summary = f"{booking.resource.title}"
        description = f"Booking for {booking.resource.title}\\n"
        description += f"Location: {booking.resource.location}\\n"
        description += f"Status: {booking.status}"
        
        # Build event
        event_lines = [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{dtstamp}Z",
            f"DTSTART:{dtstart}",
            f"DTEND:{dtend}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            f"LOCATION:{booking.resource.location}",
            "STATUS:CONFIRMED" if booking.status == "approved" else "STATUS:TENTATIVE",
            "END:VEVENT",
        ]
        lines.extend(event_lines)
    
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)


def generate_ical_for_resource(resource: Resource, bookings: List[Booking] = None) -> str:
    """
    Generate iCal content for a resource's availability/bookings.
    
    Args:
        resource: Resource object
        bookings: Optional list of bookings for this resource
    
    Returns:
        iCal formatted string
    """
    if bookings is None:
        bookings = resource.bookings
    
    title = f"{resource.title} - Bookings"
    return generate_ical_for_bookings(bookings, title=title)


"""
Analytics and Usage Reports Service

Computes usage statistics for resources, bookings, and departments.
"""
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from collections import defaultdict
from ...extensions import db
from ...models.booking import Booking
from ...models.resource import Resource
from ...models.user import User


def bookings_per_category(start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> Dict[str, int]:
    """
    Count bookings grouped by resource category.
    
    Args:
        start_date: Optional start date filter
        end_date: Optional end date filter
    
    Returns:
        dict mapping category -> count
    """
    query = db.session.query(Resource.category, db.func.count(Booking.booking_id)).join(
        Booking, Resource.resource_id == Booking.resource_id
    )
    
    if start_date:
        query = query.filter(Booking.start_time >= start_date)
    if end_date:
        query = query.filter(Booking.start_time <= end_date)
    
    # Only count approved/completed bookings
    query = query.filter(Booking.status.in_(["approved", "completed"]))
    
    results = query.group_by(Resource.category).all()
    return {category or "Uncategorized": count for category, count in results}


def bookings_per_department(start_date: Optional[datetime] = None, end_date: Optional[datetime] = None) -> Dict[str, int]:
    """
    Count bookings grouped by user department.
    
    Args:
        start_date: Optional start date filter
        end_date: Optional end date filter
    
    Returns:
        dict mapping department -> count
    """
    query = db.session.query(User.department, db.func.count(Booking.booking_id)).join(
        Booking, User.user_id == Booking.user_id
    )
    
    if start_date:
        query = query.filter(Booking.start_time >= start_date)
    if end_date:
        query = query.filter(Booking.start_time <= end_date)
    
    query = query.filter(Booking.status.in_(["approved", "completed"]))
    
    results = query.group_by(User.department).all()
    return {dept or "No Department": count for dept, count in results}


def top_resources_by_usage(limit: int = 10, start_date: Optional[datetime] = None, 
                          end_date: Optional[datetime] = None) -> List[Dict]:
    """
    Get top N most used resources.
    
    Args:
        limit: Number of resources to return
        start_date: Optional start date filter
        end_date: Optional end date filter
    
    Returns:
        List of dicts with keys: resource_id, title, booking_count
    """
    query = db.session.query(
        Resource.resource_id,
        Resource.title,
        db.func.count(Booking.booking_id).label("booking_count")
    ).join(Booking, Resource.resource_id == Booking.resource_id)
    
    if start_date:
        query = query.filter(Booking.start_time >= start_date)
    if end_date:
        query = query.filter(Booking.start_time <= end_date)
    
    query = query.filter(Booking.status.in_(["approved", "completed"]))
    
    results = query.group_by(Resource.resource_id, Resource.title).order_by(
        db.func.count(Booking.booking_id).desc()
    ).limit(limit).all()
    
    return [
        {
            "resource_id": r.resource_id,
            "title": r.title,
            "booking_count": r.booking_count,
        }
        for r in results
    ]


def resource_utilization_stats(resource_id: int, start_date: Optional[datetime] = None,
                               end_date: Optional[datetime] = None) -> Dict:
    """
    Get utilization statistics for a specific resource.
    
    Returns:
        dict with keys: total_bookings, total_hours, avg_booking_duration
    """
    query = Booking.query.filter_by(resource_id=resource_id)
    query = query.filter(Booking.status.in_(["approved", "completed"]))
    
    if start_date:
        query = query.filter(Booking.start_time >= start_date)
    if end_date:
        query = query.filter(Booking.start_time <= end_date)
    
    bookings = query.all()
    
    total_bookings = len(bookings)
    total_hours = sum(
        (b.end_time - b.start_time).total_seconds() / 3600
        for b in bookings
    )
    avg_duration = total_hours / total_bookings if total_bookings > 0 else 0
    
    return {
        "total_bookings": total_bookings,
        "total_hours": round(total_hours, 2),
        "avg_booking_duration": round(avg_duration, 2),
    }


def get_analytics_summary(start_date: Optional[datetime] = None, 
                         end_date: Optional[datetime] = None) -> Dict:
    """
    Get a comprehensive analytics summary.
    
    Returns:
        dict with various analytics metrics
    """
    if not end_date:
        end_date = datetime.utcnow()
    if not start_date:
        start_date = end_date - timedelta(days=30)  # Last 30 days default
    
    return {
        "period": {
            "start": start_date,
            "end": end_date,
        },
        "bookings_by_category": bookings_per_category(start_date, end_date),
        "bookings_by_department": bookings_per_department(start_date, end_date),
        "top_resources": top_resources_by_usage(10, start_date, end_date),
    }


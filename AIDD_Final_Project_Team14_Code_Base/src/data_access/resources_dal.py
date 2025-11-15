from datetime import datetime
from sqlalchemy import or_
from ..extensions import db
from ..models.resource import Resource
from ..models.booking import Booking
from ..models.review import Review

def create_resource(**kwargs):
    r = Resource(**kwargs)
    db.session.add(r)
    db.session.commit()
    return r

def update_resource(resource: Resource, **kwargs):
    for k, v in kwargs.items():
        setattr(resource, k, v)
    db.session.commit()
    return resource

def delete_resource(resource: Resource):
    db.session.delete(resource)
    db.session.commit()

def get_resource(resource_id: int):
    return Resource.query.get(resource_id)

def list_resources_for_owner(owner_id: int):
    return Resource.query.filter_by(owner_id=owner_id).all()

def search_resources(q=None, category=None, location=None, capacity=None,
                     start_time: datetime | None = None,
                     end_time: datetime | None = None,
                     order_by: str = "recent",
                     statuses: list[str] | None = None):
    """Search resources with optional availability + sorting.

    Availability check: simple approach that excludes resources which have an approved
    booking overlapping the requested window.
    """
    query = Resource.query
    if statuses:
        query = query.filter(Resource.status.in_(statuses))
    else:
        query = query.filter(Resource.status == "published")

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Resource.title.ilike(like),
                Resource.description.ilike(like),
                Resource.location.ilike(like),
                Resource.category.ilike(like),
            )
        )

    if category:
        query = query.filter(Resource.category.ilike(f"%{category}%"))
    if location:
        query = query.filter(Resource.location.ilike(f"%{location}%"))
    if capacity:
        query = query.filter(Resource.capacity >= capacity)

    resources = query.all()

    # Filter by availability if a time window is provided
    if start_time and end_time:
        available = []
        for r in resources:
            overlap = Booking.query.filter(
                Booking.resource_id == r.resource_id,
                Booking.status.in_(["pending", "approved"]),
                Booking.start_time < end_time,
                Booking.end_time > start_time,
            ).first()
            if not overlap:
                available.append(r)
        resources = available

    # Sort options
    if order_by == "recent":
        resources.sort(key=lambda r: r.created_at or datetime.min, reverse=True)
    elif order_by == "most_booked":
        # simple count of bookings
        resources.sort(key=lambda r: len(r.bookings), reverse=True)
    elif order_by == "top_rated":
        def avg_rating(res):
            if not res.reviews:
                return 0
            return sum(rv.rating for rv in res.reviews) / len(res.reviews)
        resources.sort(key=avg_rating, reverse=True)

    return resources

from sqlalchemy import func
from ..extensions import db
from ..models.review import Review


def get_average_rating_for_resource(resource_id: int):
    avg, count = (
        db.session.query(func.avg(Review.rating), func.count(Review.review_id))
        .filter(Review.resource_id == resource_id)
        .first()
    )
    if avg is None:
        return 0, 0
    return float(avg), int(count)


def get_average_host_rating(host_id: int | None):
    if not host_id:
        return 0, 0
    avg, count = (
        db.session.query(func.avg(Review.host_rating), func.count(Review.host_rating))
        .filter(
            Review.host_id == host_id,
            Review.host_rating.isnot(None),
        )
        .first()
    )
    if avg is None:
        return 0, 0
    return float(avg), int(count)


def build_resource_rating_map(resource_ids: list[int]):
    if not resource_ids:
        return {}
    unique_ids = list({rid for rid in resource_ids if rid is not None})
    summary = {rid: {"avg": 0.0, "count": 0} for rid in unique_ids}
    if not unique_ids:
        return summary
    rows = (
        db.session.query(Review.resource_id, func.avg(Review.rating), func.count(Review.review_id))
        .filter(Review.resource_id.in_(unique_ids))
        .group_by(Review.resource_id)
        .all()
    )
    for resource_id, avg, count in rows:
        summary[resource_id] = {"avg": float(avg or 0), "count": int(count)}
    return summary


def build_host_rating_map(host_ids: list[int]):
    if not host_ids:
        return {}
    unique_ids = list({hid for hid in host_ids if hid is not None})
    summary = {hid: {"avg": 0.0, "count": 0} for hid in unique_ids}
    if not unique_ids:
        return summary
    rows = (
        db.session.query(Review.host_id, func.avg(Review.host_rating), func.count(Review.host_rating))
        .filter(
            Review.host_id.in_(unique_ids),
            Review.host_rating.isnot(None),
        )
        .group_by(Review.host_id)
        .all()
    )
    for host_id, avg, count in rows:
        summary[host_id] = {"avg": float(avg or 0), "count": int(count)}
    return summary

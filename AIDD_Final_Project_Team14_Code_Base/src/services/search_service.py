"""
Search Service

Handles search and filtering logic for resources, delegating to DAL.
"""
from datetime import datetime
from typing import Optional
from ..data_access.resources_dal import search_resources as dal_search_resources
from ..models.resource import Resource


def search_resources(
    keyword: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    min_capacity: Optional[int] = None,
    availability_start: Optional[datetime] = None,
    availability_end: Optional[datetime] = None,
    sort_by: str = "recent",
    statuses: Optional[list[str]] = None,
) -> list[Resource]:
    """
    Search resources with filters and sorting.
    
    Args:
        keyword: Search term matching title, description, location, category
        category: Filter by category (partial match)
        location: Filter by location (partial match)
        min_capacity: Minimum capacity required
        availability_start: Start of availability window
        availability_end: End of availability window
        sort_by: Sort option - "recent", "most_booked", or "top_rated"
        statuses: List of statuses to include (default: ["published"])
    
    Returns:
        List of matching Resource objects
    """
    # Default to published resources if no status filter specified
    if statuses is None:
        statuses = ["published"]
    
    results = dal_search_resources(
        q=keyword,
        category=category,
        location=location,
        capacity=min_capacity,
        start_time=availability_start,
        end_time=availability_end,
        order_by=sort_by,
        statuses=statuses,
    )
    
    return results


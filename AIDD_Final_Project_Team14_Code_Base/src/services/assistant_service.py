"""
Resource Concierge Assistant Service

Enhanced assistant with booking capabilities and database manipulation.
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import re
from ..services.search_service import search_resources
from ..data_access.resources_dal import get_resource
from ..services.booking_service import can_book, create_booking_with_workflow
from ..data_access.bookings_dal import get_bookings_for_user


def parse_intent(query: str) -> Dict[str, Any]:
    """
    Parse user query to extract intent and parameters.
    
    Returns:
        dict with keys: intent, params
    """
    query_lower = query.lower().strip()
    
    # Intent: Book/Reserve a resource
    if any(word in query_lower for word in ["book", "reserve", "schedule", "book me"]):
        return {
            "intent": "book_resource",
            "params": _extract_booking_params(query),
        }
    
    # Intent: Check my bookings
    if any(word in query_lower for word in ["my bookings", "my reservations", "what did i book", "show my bookings"]):
        return {
            "intent": "my_bookings",
            "params": {},
        }
    
    # Intent: Message/Chat with owner
    if any(word in query_lower for word in ["message", "chat", "contact", "talk to", "speak with", "reach out", "ask", "contact owner", "message owner"]):
        return {
            "intent": "message_owner",
            "params": _extract_resource_from_query(query),
        }
    
    # Intent: Contact owner (explicit)
    if any(word in query_lower for word in ["contact owner", "message owner", "talk to owner"]):
        return {
            "intent": "contact_owner",
            "params": _extract_resource_from_query(query),
        }
    
    # Intent: availability check
    if any(word in query_lower for word in ["free", "available", "open"]):
        time_params = _extract_time_from_query(query)
        return {
            "intent": "check_availability",
            "params": time_params,
        }
    
    # Intent: search by location
    if any(word in query_lower for word in ["in", "at", "location"]):
        location = _extract_location_from_query(query)
        if location:
            return {
                "intent": "search_location",
                "params": {"location": location},
            }
    
    # Intent: search by equipment
    if any(word in query_lower for word in ["equipment", "has", "with", "av", "projector", "whiteboard"]):
        equipment = _extract_equipment_from_query(query)
        return {
            "intent": "search_equipment",
            "params": {"keyword": equipment or query},
        }
    
    # Intent: search by category
    if any(word in query_lower for word in ["study room", "lab", "space", "room", "auditorium"]):
        category = _extract_category_from_query(query)
        return {
            "intent": "search_category",
            "params": {"category": category or query},
        }
    
    # Default: general search
    return {
        "intent": "general_search",
        "params": {"keyword": query},
    }


def _extract_booking_params(query: str) -> Dict[str, Any]:
    """Extract booking parameters from query."""
    query_lower = query.lower()
    params = {}
    
    # Extract resource name
    resource_keywords = ["wells", "luddy", "kelley", "auditorium", "spea", "room 401", "room"]
    for keyword in resource_keywords:
        if keyword in query_lower:
            params["resource_keyword"] = keyword
            break
    
    # Extract time
    time_params = _extract_time_from_query(query)
    params.update(time_params)
    
    # Extract duration (default 1 hour)
    duration_match = re.search(r'(\d+)\s*(?:hour|hr|h)', query_lower)
    if duration_match:
        hours = int(duration_match.group(1))
        if params.get("start_time"):
            params["end_time"] = params["start_time"] + timedelta(hours=hours)
    
    return params


def _extract_time_from_query(query: str) -> Dict[str, Any]:
    """Extract time information from query."""
    query_lower = query.lower()
    params = {}
    now = datetime.utcnow()
    
    # Check for "tomorrow"
    if "tomorrow" in query_lower:
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        params["start_time"] = tomorrow.replace(hour=9)  # Default 9 AM
        params["end_time"] = tomorrow.replace(hour=17)  # Default 5 PM
    
    # Check for "today"
    elif "today" in query_lower:
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        params["start_time"] = today.replace(hour=9)
        params["end_time"] = today.replace(hour=17)
    
    # Check for time mentions (e.g., "2pm", "14:00", "2:00 pm")
    time_patterns = [
        r'(\d{1,2})\s*(?:pm|am)',
        r'(\d{1,2}):(\d{2})\s*(?:pm|am)?',
    ]
    
    hour = None
    minute = 0
    
    for pattern in time_patterns:
        match = re.search(pattern, query_lower)
        if match:
            hour = int(match.group(1))
            if len(match.groups()) > 1 and match.group(2):
                minute = int(match.group(2))
            
            # Handle AM/PM
            if "pm" in query_lower and hour < 12:
                hour += 12
            elif "am" in query_lower and hour == 12:
                hour = 0
            
            break
    
    if hour is not None:
        base_date = now
        if "tomorrow" in query_lower:
            base_date = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        elif "today" in query_lower:
            base_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        params["start_time"] = base_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if not params.get("end_time"):
            params["end_time"] = params["start_time"] + timedelta(hours=1)
    
    return params


def _extract_location_from_query(query: str) -> Optional[str]:
    """Extract location from query."""
    locations = ["luddy", "wells", "kelley", "auditorium", "spea", "oneill", "bloomington"]
    query_lower = query.lower()
    
    for loc in locations:
        if loc in query_lower:
            location_map = {
                "luddy": "Luddy Hall",
                "wells": "Wells Library",
                "kelley": "Kelley",
                "auditorium": "IU Auditorium",
                "spea": "SPEA",
                "oneill": "O'Neill",
            }
            return location_map.get(loc, loc.title())
    
    return None


def _extract_equipment_from_query(query: str) -> Optional[str]:
    """Extract equipment mentions from query."""
    equipment_keywords = ["projector", "whiteboard", "av", "computer", "monitor", "printer"]
    query_lower = query.lower()
    
    for eq in equipment_keywords:
        if eq in query_lower:
            return eq
    
    return None


def _extract_category_from_query(query: str) -> Optional[str]:
    """Extract category from query."""
    categories = ["study room", "lab", "computer lab", "collaboration space", "event space"]
    query_lower = query.lower()
    
    for cat in categories:
        if cat in query_lower:
            return cat.title()
    
    return None


def handle_query(query: str, user_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Process a user query and return a response with resources/actions.
    
    Returns:
        dict with keys: response_text, resources, actions, booking_result
    """
    try:
        intent_data = parse_intent(query)
        intent = intent_data["intent"]
        params = intent_data["params"]
        
        # Handle booking intent
        if intent == "book_resource" and user_id:
            return _handle_booking_intent(query, params, user_id)
        
        # Handle my bookings intent
        if intent == "my_bookings" and user_id:
            return _handle_my_bookings_intent(user_id)
        
        # Handle message owner intent
        if intent == "message_owner":
            return _handle_message_owner_intent(params)
        
        # Handle contact owner intent
        if intent == "contact_owner":
            return _handle_contact_owner_intent(params)
        
        # Execute search based on intent
        results = []
        response = ""
        
        if intent == "check_availability":
            start = params.get("start_time")
            end = params.get("end_time")
            results = search_resources(
                availability_start=start,
                availability_end=end,
                sort_by="recent",
            )
            if results:
                response = f"I found {len(results)} available resource(s) for that time:"
            else:
                response = "I couldn't find any available resources for that time. Would you like to search for a different time?"
        
        elif intent == "search_location":
            location = params.get("location")
            results = search_resources(
                location=location,
                sort_by="recent",
            )
            if results:
                response = f"I found {len(results)} resource(s) at {location}:"
            else:
                response = f"I couldn't find any resources at {location}."
        
        elif intent == "search_equipment":
            keyword = params.get("keyword", query)
            results = search_resources(
                keyword=keyword,
                sort_by="recent",
            )
            if results:
                response = f"I found {len(results)} resource(s) with that equipment:"
            else:
                response = "I couldn't find any resources matching that equipment."
        
        elif intent == "search_category":
            category = params.get("category")
            results = search_resources(
                category=category,
                sort_by="recent",
            )
            if results:
                response = f"I found {len(results)} {category} resource(s):"
            else:
                response = f"I couldn't find any {category} resources."
        
        else:  # general_search
            results = search_resources(
                keyword=query,
                sort_by="recent",
            )
            if results:
                response = f"I found {len(results)} resource(s) matching your search:"
            else:
                response = "I couldn't find any resources matching your query. Try being more specific! You can ask me to book a room, search by location, or check availability."
        
        # Format resources for response
        resource_list = []
        for res in results[:5]:  # Limit to top 5
            resource_list.append({
                "id": res.resource_id,
                "title": res.title,
                "location": res.location,
                "category": res.category,
                "capacity": res.capacity,
            })
        
        # Generate action suggestions
        actions = []
        if resource_list:
            actions.append({
                "type": "view_resource",
                "text": f"View {resource_list[0]['title']}",
                "url": f"/resources/{resource_list[0]['id']}",
            })
            start = params.get("start_time")
            end = params.get("end_time")
            if start and end:
                actions.append({
                    "type": "book_resource",
                    "text": f"Book {resource_list[0]['title']}",
                    "url": f"/bookings/resource/{resource_list[0]['id']}/new?start_time={start.isoformat()}",
                })
        
        return {
            "response_text": response,
            "resources": resource_list,
            "actions": actions,
            "intent": intent,
            "flow_type": intent,  # Pass intent as flow_type for frontend
        }
    
    except Exception as e:
        return {
            "response_text": f"I encountered an error processing your request: {str(e)}. Please try rephrasing your question.",
            "resources": [],
            "actions": [],
            "error": str(e),
        }


def _handle_booking_intent(query: str, params: Dict, user_id: int) -> Dict[str, Any]:
    """Handle booking intent - show resources first, then ask for time."""
    resource_keyword = params.get("resource_keyword")
    start_time = params.get("start_time")
    end_time = params.get("end_time")
    
    # If no resource selected yet, show available resources
    if not resource_keyword or not params.get("resource_id"):
        # Search for resources
        results = []
        if resource_keyword:
            results = search_resources(keyword=resource_keyword, sort_by="recent")
        else:
            # Show all published resources
            results = search_resources(sort_by="recent")
        
        if not results:
            return {
                "response_text": "I couldn't find any resources matching your request. Would you like to browse all available resources?",
                "resources": [],
                "actions": [{
                    "type": "browse_resources",
                    "text": "Browse All Resources",
                    "url": "/resources/",
                }],
            }
        
        # Show resources for selection
        return {
            "response_text": f"I found {len(results)} resource(s). Please select one to book:",
            "resources": [{
                "id": r.resource_id,
                "title": r.title,
                "location": r.location,
                "capacity": r.capacity,
            } for r in results[:10]],
            "actions": [],
            "booking_flow": "select_resource",
            "intent": "book_resource",
        }
    
    # Resource selected, now ask for time
    resource_id = params.get("resource_id")
    if not resource_id:
        return {
            "response_text": "Please select a resource first.",
            "resources": [],
            "actions": [],
        }
    
    resource = get_resource(resource_id)
    if not resource:
        return {
            "response_text": "Resource not found. Please try selecting another resource.",
            "resources": [],
            "actions": [],
        }
    
    # If time not provided, ask for it
    if not start_time or not end_time:
        return {
            "response_text": f"Great! You selected {resource.title}. Now, when would you like to book it? Please specify the date and time, for example: 'Tomorrow at 2pm' or 'Next Monday from 10am to 12pm'.",
            "resources": [{
                "id": resource.resource_id,
                "title": resource.title,
                "location": resource.location,
            }],
            "actions": [{
                "type": "book_resource",
                "text": f"Book {resource.title}",
                "url": f"/bookings/resource/{resource.resource_id}/new",
            }],
            "booking_flow": "select_time",
            "selected_resource_id": resource_id,
        }
    
    # Both resource and time provided, attempt booking
    # Check if available
    if not can_book(resource.resource_id, start_time, end_time):
        return {
            "response_text": f"Sorry, {resource.title} is not available at that time. Would you like to try a different time?",
            "resources": [{
                "id": resource.resource_id,
                "title": resource.title,
                "location": resource.location,
            }],
            "actions": [{
                "type": "view_resource",
                "text": f"View {resource.title}",
                "url": f"/resources/{resource.resource_id}",
            }, {
                "type": "book_resource",
                "text": f"Try Different Time",
                "url": f"/bookings/resource/{resource.resource_id}/new",
            }],
        }
    
    # Attempt booking
    try:
        bookings, status = create_booking_with_workflow(
            resource,
            user_id,
            start_time,
            end_time,
            recurrence_rule=None,
            recurrence_plan=None,
        )
        
        if bookings and len(bookings) > 0:
            booking = bookings[0]
            if status == "approved":
                return {
                    "response_text": f"✅ Successfully booked {resource.title} for {start_time.strftime('%B %d, %Y at %I:%M %p')}! Your booking is confirmed.",
                    "resources": [],
                    "actions": [{
                        "type": "view_bookings",
                        "text": "View My Bookings",
                        "url": "/bookings/my",
                    }],
                    "booking_result": {
                        "success": True,
                        "status": status,
                        "booking_id": booking.booking_id,
                    },
                }
            else:
                return {
                    "response_text": f"📋 Booking request submitted for {resource.title} on {start_time.strftime('%B %d, %Y at %I:%M %p')}. It's pending approval and you'll be notified once reviewed.",
                    "resources": [],
                    "actions": [{
                        "type": "view_bookings",
                        "text": "View My Bookings",
                        "url": "/bookings/my",
                    }],
                    "booking_result": {
                        "success": True,
                        "status": status,
                        "booking_id": booking.booking_id,
                    },
                }
    except Exception as e:
        return {
            "response_text": f"I encountered an error while booking: {str(e)}. Please try again or book manually.",
            "resources": [],
            "actions": [{
                "type": "view_resource",
                "text": f"View {resource.title}",
                "url": f"/resources/{resource.resource_id}",
            }],
        }
    
    return {
        "response_text": "I couldn't complete the booking. Please try again.",
        "resources": [],
        "actions": [],
    }


def _extract_resource_from_query(query: str) -> Dict[str, Any]:
    """Extract resource information from query for messaging."""
    resource_keywords = ["wells", "luddy", "kelley", "auditorium", "spea", "room 401", "room"]
    query_lower = query.lower()
    
    for keyword in resource_keywords:
        if keyword in query_lower:
            return {"resource_keyword": keyword}
    
    return {}


def _handle_message_owner_intent(params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle intent to message a resource owner."""
    resource_keyword = params.get("resource_keyword")
    
    if not resource_keyword:
        return {
            "response_text": "I can help you message a resource owner! Please specify which resource, for example: 'Message the owner of Wells Library Room 401' or 'I want to chat with the owner of Luddy Hall'.",
            "resources": [],
            "actions": [{
                "type": "browse_resources",
                "text": "Browse Resources",
                "url": "/resources/",
            }],
        }
    
    # Search for the resource
    results = search_resources(keyword=resource_keyword, sort_by="recent")
    
    if not results:
        return {
            "response_text": f"I couldn't find a resource matching '{resource_keyword}'. Would you like to browse all resources?",
            "resources": [],
            "actions": [{
                "type": "browse_resources",
                "text": "Browse Resources",
                "url": "/resources/",
            }],
        }
    
    resource = results[0]
    
    if not resource.owner_id:
        return {
            "response_text": f"Sorry, {resource.title} doesn't have an assigned owner to message.",
            "resources": [{
                "id": resource.resource_id,
                "title": resource.title,
                "location": resource.location,
            }],
            "actions": [{
                "type": "view_resource",
                "text": f"View {resource.title}",
                "url": f"/resources/{resource.resource_id}",
            }],
        }
    
    return {
        "response_text": f"I'll connect you with the owner of {resource.title}. You can ask questions, report issues, or discuss your booking needs in real-time!",
        "resources": [{
            "id": resource.resource_id,
            "title": resource.title,
            "location": resource.location,
        }],
        "actions": [{
            "type": "message_owner",
            "text": f"💬 Chat with {resource.title} Owner",
            "url": f"/messages/resource/{resource.resource_id}/owner",
        }, {
            "type": "view_resource",
            "text": f"View {resource.title}",
            "url": f"/resources/{resource.resource_id}",
        }],
    }


def _handle_contact_owner_intent(params: Dict[str, Any]) -> Dict[str, Any]:
    """Handle intent to contact/message a resource owner."""
    resource_keyword = params.get("resource_keyword")
    
    if not resource_keyword:
        # Show all resources with owners
        results = search_resources(sort_by="recent")
        resources_with_owners = [r for r in results if r.owner_id]
        
        if not resources_with_owners:
            return {
                "response_text": "I couldn't find any resources with owners to contact. Would you like to browse all resources?",
                "resources": [],
                "actions": [{
                    "type": "browse_resources",
                    "text": "Browse Resources",
                    "url": "/resources/",
                }],
                "intent": "contact_owner",
            }
        
        return {
            "response_text": f"I found {len(resources_with_owners)} resource(s) with owners. Select one to message:",
            "resources": [{
                "id": r.resource_id,
                "title": r.title,
                "location": r.location,
                "capacity": r.capacity,
            } for r in resources_with_owners[:10]],
            "actions": [{
                "type": "browse_resources",
                "text": "Browse All Resources",
                "url": "/resources/",
            }],
            "intent": "contact_owner",
        }
    
    # Search for specific resource
    results = search_resources(keyword=resource_keyword, sort_by="recent")
    
    if not results:
        return {
            "response_text": f"I couldn't find a resource matching '{resource_keyword}'. Would you like to browse all resources?",
            "resources": [],
            "actions": [{
                "type": "browse_resources",
                "text": "Browse Resources",
                "url": "/resources/",
            }],
            "intent": "contact_owner",
        }
    
    resource = results[0]
    
    if not resource.owner_id:
        return {
            "response_text": f"Sorry, {resource.title} doesn't have an assigned owner to contact.",
            "resources": [{
                "id": resource.resource_id,
                "title": resource.title,
                "location": resource.location,
                "capacity": resource.capacity,
            }],
            "actions": [{
                "type": "view_resource",
                "text": f"View {resource.title}",
                "url": f"/resources/{resource.resource_id}",
            }],
            "intent": "contact_owner",
        }
    
    return {
        "response_text": f"I'll connect you with the owner of {resource.title}. You can ask questions, report issues, or discuss your booking needs in real-time!",
        "resources": [{
            "id": resource.resource_id,
            "title": resource.title,
            "location": resource.location,
            "capacity": resource.capacity,
        }],
        "actions": [{
            "type": "message_owner",
            "text": f"💬 Chat with {resource.title} Owner",
            "url": f"/messages/resource/{resource.resource_id}/owner",
        }, {
            "type": "view_resource",
            "text": f"View {resource.title}",
            "url": f"/resources/{resource.resource_id}",
        }],
        "intent": "contact_owner",
    }


def _handle_my_bookings_intent(user_id: int) -> Dict[str, Any]:
    """Handle my bookings intent - show only user's bookings with improved formatting."""
    try:
        bookings = get_bookings_for_user(user_id)
        now = datetime.utcnow()
        
        upcoming = [b for b in bookings if b.start_time >= now]
        upcoming.sort(key=lambda b: b.start_time)
        
        if not upcoming:
            return {
                "response_text": "You don't have any upcoming bookings at the moment.",
                "resources": [],
                "actions": [],
                "bookings": [],
                "intent": "my_bookings",
            }
        
        # Format response text
        if len(upcoming) == 1:
            response = f"You have 1 upcoming booking:"
        else:
            response = f"You have {len(upcoming)} upcoming booking{'s' if len(upcoming) > 1 else ''}:"
        
        # Format bookings data for frontend
        bookings_data = []
        for booking in upcoming[:10]:  # Limit to 10 for display
            date_str = booking.start_time.strftime('%B %d, %Y')
            time_str = f"{booking.start_time.strftime('%I:%M %p')} to {booking.end_time.strftime('%I:%M %p')}"
            bookings_data.append({
                "id": booking.booking_id,
                "resource_title": booking.resource.title,
                "resource_id": booking.resource_id,
                "location": booking.resource.location or "N/A",
                "date": date_str,
                "time": time_str,
                "start_time": booking.start_time.isoformat(),
                "end_time": booking.end_time.isoformat(),
                "status": booking.status,
                "status_display": booking.status.title(),
            })
        
        return {
            "response_text": response,
            "resources": [],
            "actions": [{
                "type": "view_bookings",
                "text": "View All My Bookings",
                "url": "/bookings/my",
            }],
            "bookings": bookings_data,
            "intent": "my_bookings",
        }
    except Exception as e:
        return {
            "response_text": f"I encountered an error retrieving your bookings: {str(e)}",
            "resources": [],
            "actions": [],
            "bookings": [],
        }

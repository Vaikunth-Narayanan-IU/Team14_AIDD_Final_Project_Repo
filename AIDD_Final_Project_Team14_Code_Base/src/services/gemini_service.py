"""
Google Gemini Integration Service

This service integrates Google Gemini AI into the chatbot, strictly configured to:
- Only use internal data from the database (resources, bookings, reviews)
- Never access external internet information
- Never use web search or external plugins
- Only work with data explicitly passed in the request
"""
import os
from typing import Optional, Dict, Any, List
from datetime import datetime
import google.generativeai as genai
from ..extensions import db
from ..models.resource import Resource
from ..models.booking import Booking
from ..models.review import Review
from ..models.user import User
from ..services.search_service import search_resources
from ..data_access.resources_dal import get_resource
from ..data_access.bookings_dal import get_bookings_for_user
from ..services.rating_service import build_resource_rating_map


def _get_gemini_api_key() -> Optional[str]:
    """Get Gemini API key from environment variable."""
    return os.getenv('GEMINI_API_KEY')


def _build_internal_context(user_id: Optional[int] = None) -> str:
    """
    Build context string from internal database data only.
    This is the ONLY data that will be sent to Gemini.
    """
    context_parts = []
    
    # Get all published resources
    resources = Resource.query.filter_by(status="published").all()
    context_parts.append(f"=== AVAILABLE RESOURCES ({len(resources)} total) ===")
    
    for resource in resources[:50]:  # Limit to 50 to avoid token limits
        resource_info = f"""
Resource ID: {resource.resource_id}
Title: {resource.title}
Category: {resource.category or 'N/A'}
Location: {resource.location or 'N/A'}
Capacity: {resource.capacity or 'N/A'}
Description: {resource.description or 'N/A'}
Equipment: {', '.join(resource.equipment_list) if resource.equipment_list else 'None'}
Is Restricted: {resource.is_restricted}
"""
        # Add rating info if available
        rating_map = build_resource_rating_map([resource.resource_id])
        if resource.resource_id in rating_map:
            metrics = rating_map[resource.resource_id]
            resource_info += f"Average Rating: {metrics['avg']:.1f}/5.0 ({metrics['count']} reviews)\n"
        
        context_parts.append(resource_info)
    
    # Get user's bookings if user_id provided
    if user_id:
        user_bookings = get_bookings_for_user(user_id)
        upcoming = [b for b in user_bookings if b.start_time >= datetime.utcnow()]
        upcoming.sort(key=lambda b: b.start_time)
        
        if upcoming:
            context_parts.append(f"\n=== USER'S UPCOMING BOOKINGS ({len(upcoming)} total) ===")
            for booking in upcoming[:10]:  # Limit to 10
                booking_info = f"""
Booking ID: {booking.booking_id}
Resource: {booking.resource.title} (ID: {booking.resource_id})
Start: {booking.start_time.strftime('%Y-%m-%d %H:%M')}
End: {booking.end_time.strftime('%Y-%m-%d %H:%M')}
Status: {booking.status}
"""
                context_parts.append(booking_info)
    
    # Get recent reviews (top-rated resources context)
    recent_reviews = Review.query.order_by(Review.created_at.desc()).limit(20).all()
    if recent_reviews:
        context_parts.append(f"\n=== RECENT REVIEWS ({len(recent_reviews)} shown) ===")
        for review in recent_reviews:
            review_info = f"""
Review for Resource ID {review.resource_id}:
Rating: {review.rating}/5
Comment: {review.comment or 'No comment'}
Host Rating: {review.host_rating or 'N/A'}/5
"""
            context_parts.append(review_info)
    
    return "\n".join(context_parts)


def _format_chat_history(messages: List[Dict[str, str]]) -> List:
    """Format chat history for Gemini API chat format."""
    formatted = []
    for msg in messages:
        role = "user" if msg.get("role") == "user" else "model"
        content = msg.get("content", "")
        formatted.append({"role": role, "parts": [content]})
    return formatted


def chat_with_gemini(
    query: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
    user_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Send a query to Gemini with internal context only.
    
    Args:
        query: User's query
        chat_history: Previous messages in format [{"role": "user|assistant", "content": "..."}]
        user_id: Optional user ID to include user-specific context
    
    Returns:
        Dict with keys: response_text, error (if any)
    """
    api_key = _get_gemini_api_key()
    
    if not api_key:
        return {
            "response_text": "I'm sorry, the AI assistant is not configured. Please contact support.",
            "error": "GEMINI_API_KEY not set"
        }
    
    try:
        # Configure Gemini
        genai.configure(api_key=api_key)
        
        # Get model - using gemini-2.5-flash for text generation (fast and efficient)
        # IMPORTANT: We do NOT enable any tools, plugins, or web search
        model = genai.GenerativeModel(
            'gemini-2.5-flash',
            # Explicitly disable any external features
            generation_config={
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 40,
                "max_output_tokens": 1024,
            }
        )
        
        # Build internal context from database
        internal_context = _build_internal_context(user_id)
        
        # Build system prompt that emphasizes using ONLY internal data
        system_prompt = """You are a helpful resource concierge assistant for MyCampus, a campus resource booking system.

CRITICAL RULES:
1. You MUST ONLY use information provided in the context below. Never use external internet information.
2. You do NOT have access to web search, external plugins, or any external data sources.
3. All your responses must be based solely on the internal database information provided.
4. If you don't have information in the context, say so clearly - do not make up information.
5. Help users find resources, book spaces, check availability, and answer questions about the system.
6. Be friendly, concise, and helpful.
7. DO NOT mention that you are an AI assistant or discuss your nature. Just help users with their resource booking needs naturally.
8. Respond as if you are a knowledgeable staff member helping with campus resources, not as a generic AI.

FORMATTING GUIDELINES:
- Use natural, conversational language. Avoid bullet points with asterisks (*) or technical formatting.
- For bookings, present them in a friendly, readable format like: "You have a booking for [Resource Name] on [Date] from [Time] to [Time]. Status: [Status]"
- For multiple items, use simple line breaks or numbered lists (1., 2., 3.) instead of asterisks.
- Format dates in a natural way (e.g., "November 27th" or "November 27, 2025" instead of "2025-11-27").
- Format times in a readable way (e.g., "4:00 PM" is good, but make it flow naturally in sentences).
- Keep responses concise but warm and helpful.

INTERNAL DATABASE CONTEXT:
"""
        
        # Combine system prompt with internal context
        full_prompt = system_prompt + "\n" + internal_context + "\n\n=== END OF INTERNAL CONTEXT ===\n\n"
        
        # Format chat history if provided
        history = _format_chat_history(chat_history or [])
        
        # Build the prompt with context and history
        if history:
            # Format previous conversation for context
            conversation_text = "\n\nPrevious conversation:\n"
            for msg in history:
                role_label = "User" if msg["role"] == "user" else "Assistant"
                conversation_text += f"{role_label}: {msg['parts'][0]}\n"
            
            # Combine everything into a single prompt
            user_prompt = full_prompt + conversation_text + f"\n\nCurrent user query: {query}"
        else:
            # First message - include context
            user_prompt = full_prompt + f"\n\nUser query: {query}"
        
        # Generate response using single prompt (Gemini-pro doesn't support chat sessions in this version)
        response = model.generate_content(user_prompt)
        
        # Extract response text
        response_text = response.text if response.text else "I'm sorry, I couldn't generate a response. Please try again."
        
        return {
            "response_text": response_text,
            "error": None
        }
        
    except Exception as e:
        return {
            "response_text": f"I encountered an error: {str(e)}. Please try again or contact support.",
            "error": str(e)
        }


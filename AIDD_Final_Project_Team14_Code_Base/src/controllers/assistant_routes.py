"""
Resource Concierge Assistant Routes

Chatbot-style assistant for helping users find and book resources.
Integrated with Google Gemini AI for enhanced responses.
"""
from flask import Blueprint, render_template, request, jsonify, session
from flask_login import login_required, current_user
from ..services.assistant_service import handle_query
from ..services.gemini_service import chat_with_gemini
from ..extensions import csrf

assistant_bp = Blueprint("assistant", __name__, template_folder="../views/assistant")


def _get_chat_history():
    """Get chat history from session."""
    return session.get('chat_history', [])


def _add_to_chat_history(role: str, content: str, max_messages: int = 10):
    """Add message to chat history in session."""
    if 'chat_history' not in session:
        session['chat_history'] = []
    
    session['chat_history'].append({"role": role, "content": content})
    
    # Keep only last N messages to avoid session bloat
    if len(session['chat_history']) > max_messages:
        session['chat_history'] = session['chat_history'][-max_messages:]
    
    session.modified = True


@assistant_bp.route("/", methods=["GET", "POST"])
@login_required
def assistant():
    """Main assistant chat interface."""
    if request.method == "POST":
        # Handle AJAX chat requests
        if request.is_json:
            data = request.get_json()
            query = data.get("query", "").strip()
            use_gemini = data.get("use_gemini", True)  # Default to using Gemini
            
            if not query:
                return jsonify({"error": "Query is required"}), 400
            
            try:
                # If Gemini is enabled and API key is set, use Gemini
                if use_gemini:
                    chat_history = _get_chat_history()
                    gemini_response = chat_with_gemini(
                        query=query,
                        chat_history=chat_history,
                        user_id=current_user.user_id
                    )
                    
                    if gemini_response.get("error"):
                        # Fallback to rule-based if Gemini fails
                        result = handle_query(query, user_id=current_user.user_id)
                    else:
                        # Use Gemini response, but still get resources/actions from rule-based system
                        rule_result = handle_query(query, user_id=current_user.user_id)
                        
                        # Combine Gemini response with structured data
                        result = {
                            "response_text": gemini_response["response_text"],
                            "resources": rule_result.get("resources", []),
                            "actions": rule_result.get("actions", []),
                            "intent": rule_result.get("intent"),
                            "flow_type": rule_result.get("flow_type"),
                            "booking_flow": rule_result.get("booking_flow"),
                            "selected_resource_id": rule_result.get("selected_resource_id"),
                            "bookings": rule_result.get("bookings", []),  # Include bookings data
                        }
                    
                    # Add to chat history
                    _add_to_chat_history("user", query)
                    _add_to_chat_history("assistant", result.get("response_text", ""))
                else:
                    # Use rule-based system only
                    result = handle_query(query, user_id=current_user.user_id)
                    _add_to_chat_history("user", query)
                    _add_to_chat_history("assistant", result.get("response_text", ""))
                
                return jsonify(result)
            except Exception as e:
                return jsonify({
                    "error": str(e),
                    "response_text": "I encountered an error. Please try again.",
                    "resources": [],
                    "actions": [],
                }), 500
    
    return render_template("assistant/assistant.html")


# Exempt JSON endpoints from CSRF (handled by session/auth)
@csrf.exempt
@assistant_bp.route("/api/chat", methods=["POST"])
@login_required
def assistant_api():
    """
    API endpoint for assistant chat with Gemini integration.
    This is the main endpoint used by the frontend chatbot.
    """
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400
    
    data = request.get_json()
    query = data.get("query", "").strip()
    use_gemini = data.get("use_gemini", True)  # Default to using Gemini
    
    if not query:
        return jsonify({"error": "Query is required"}), 400
    
    try:
        # If Gemini is enabled and API key is set, use Gemini
        if use_gemini:
            chat_history = _get_chat_history()
            gemini_response = chat_with_gemini(
                query=query,
                chat_history=chat_history,
                user_id=current_user.user_id
            )
            
            if gemini_response.get("error") and "GEMINI_API_KEY not set" in gemini_response.get("error", ""):
                # API key not set, fallback to rule-based
                result = handle_query(query, user_id=current_user.user_id)
                result["gemini_enabled"] = False
            elif gemini_response.get("error"):
                # Other error, still try to use rule-based
                result = handle_query(query, user_id=current_user.user_id)
                result["gemini_error"] = gemini_response.get("error")
            else:
                # Use Gemini response, but still get resources/actions from rule-based system
                rule_result = handle_query(query, user_id=current_user.user_id)
                
                # Combine Gemini response with structured data
                result = {
                    "response_text": gemini_response["response_text"],
                    "resources": rule_result.get("resources", []),
                    "actions": rule_result.get("actions", []),
                    "intent": rule_result.get("intent"),
                    "flow_type": rule_result.get("flow_type"),
                    "booking_flow": rule_result.get("booking_flow"),
                    "selected_resource_id": rule_result.get("selected_resource_id"),
                    "bookings": rule_result.get("bookings", []),  # Include bookings data
                    "gemini_enabled": True,
                }
            
            # Add to chat history
            _add_to_chat_history("user", query)
            _add_to_chat_history("assistant", result.get("response_text", ""))
        else:
            # Use rule-based system only
            result = handle_query(query, user_id=current_user.user_id)
            result["gemini_enabled"] = False
            _add_to_chat_history("user", query)
            _add_to_chat_history("assistant", result.get("response_text", ""))
        
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "error": str(e),
            "response_text": "I encountered an error. Please try again.",
            "resources": [],
            "actions": [],
        }), 500


@assistant_bp.route("/api/clear-history", methods=["POST"])
@login_required
def clear_chat_history():
    """Clear chat history."""
    session.pop('chat_history', None)
    return jsonify({"success": True})



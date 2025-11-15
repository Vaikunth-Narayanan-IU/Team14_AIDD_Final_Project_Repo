# Google Gemini Integration Documentation

## Overview

The MyCampus Resource Portal chatbot is integrated with Google Gemini AI to provide intelligent, context-aware responses. The integration is **strictly configured** to only use internal data from the application's database - it never accesses external internet information, web search, or external plugins.

## Architecture

### Backend Service (`src/services/gemini_service.py`)

The Gemini service:
- Loads the API key from the `GEMINI_API_KEY` environment variable
- Retrieves internal data from the database (resources, bookings, reviews)
- Builds a context string containing only this internal data
- Sends the context + chat history to Gemini API
- Returns the AI-generated response

**Key Security Features:**
- No web search enabled
- No external plugins enabled
- No external context sources
- Only uses data explicitly retrieved from the database

### API Endpoint (`/assistant/api/chat`)

The main chat endpoint:
- Accepts POST requests with JSON body: `{"query": "user question", "use_gemini": true}`
- Maintains chat history in the user's session (last 10 messages)
- Combines Gemini responses with structured data (resources, actions) from the rule-based system
- Falls back to rule-based system if Gemini API key is not set or if there's an error

### Frontend (`src/views/assistant/assistant.html`)

The chatbot interface:
- Provides a text input for typing questions
- Shows loading indicators while waiting for responses
- Displays AI responses with resource cards and action buttons
- Maintains conversation flow with smooth scrolling

## Setup Instructions

### 1. Get a Google Gemini API Key

1. Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the generated API key

### 2. Configure the API Key

**Option A: Environment Variable (Recommended)**

Add to your `.env` file in the project root:

```bash
GEMINI_API_KEY=your_api_key_here
```

**Option B: System Environment Variable**

Export the variable in your shell:

```bash
export GEMINI_API_KEY=your_api_key_here
```

**Option C: Direct in config.py (Not Recommended for Production)**

You can set it directly in `config.py`, but this is not secure:

```python
GEMINI_API_KEY = 'your_api_key_here'
```

### 3. Install Dependencies

The integration requires the `google-generativeai` package:

```bash
pip install -r requirements.txt
```

This will install `google-generativeai==0.3.2` along with other dependencies.

### 4. Verify Setup

1. Start your Flask application:
   ```bash
   flask run
   ```

2. Navigate to `/assistant` and log in

3. Type a question in the chat input (e.g., "Find me a study room")

4. If the API key is correctly configured, you'll see AI-generated responses. If not, the system will fall back to the rule-based responses.

## How the Chatbot Flow Works

### End-to-End Flow

1. **User Input**
   - User types a question in the chat input or clicks a quick action button
   - Frontend sends POST request to `/assistant/api/chat` with the query

2. **Backend Processing**
   - Route handler receives the request
   - Retrieves chat history from session (if any)
   - Calls `chat_with_gemini()` from `gemini_service.py`

3. **Context Building**
   - Service queries database for:
     - All published resources (up to 50)
     - User's upcoming bookings (if user is logged in)
     - Recent reviews (up to 20)
   - Builds a formatted context string with this data

4. **Gemini API Call**
   - Configures Gemini model with strict settings (no web search, no plugins)
   - Sends system prompt + internal context + chat history + current query
   - Receives AI-generated response

5. **Response Processing**
   - Backend also runs the rule-based system to extract structured data (resources, actions)
   - Combines Gemini's natural language response with structured data
   - Adds conversation to chat history in session

6. **Frontend Display**
   - Shows loading indicator while processing
   - Displays AI response text
   - Renders resource cards if resources were found
   - Shows action buttons for booking, viewing, messaging, etc.

### Example Request/Response

**Request:**
```json
POST /assistant/api/chat
{
  "query": "Find me a study room with a projector",
  "use_gemini": true
}
```

**Response:**
```json
{
  "response_text": "I found several study rooms with projectors available. Here are your options...",
  "resources": [
    {
      "id": 1,
      "title": "Luddy Hall Study Room 401",
      "location": "Luddy Hall",
      "capacity": 10,
      "category": "Study Room"
    }
  ],
  "actions": [
    {
      "type": "view_resource",
      "text": "View Luddy Hall Study Room 401",
      "url": "/resources/1"
    },
    {
      "type": "book_resource",
      "text": "Book Luddy Hall Study Room 401",
      "url": "/bookings/resource/1/new"
    }
  ],
  "intent": "general_search",
  "flow_type": "default",
  "gemini_enabled": true
}
```

## Internal Data Sources

The chatbot has access to:

1. **Resources**
   - Title, description, category, location
   - Capacity, equipment list
   - Availability rules, restriction status
   - Average ratings and review counts

2. **User Bookings** (if logged in)
   - Upcoming bookings
   - Booking status, dates, times
   - Associated resources

3. **Reviews**
   - Recent reviews with ratings
   - Host ratings
   - Review comments

## Security Considerations

1. **API Key Protection**
   - API key is stored server-side only
   - Never exposed to frontend code
   - Loaded from environment variables

2. **No External Data Access**
   - Gemini is configured without web search
   - No external plugins enabled
   - Only internal database data is sent

3. **Session Management**
   - Chat history stored in server-side session
   - Limited to last 10 messages to prevent bloat
   - Session data is not persisted to database

4. **Error Handling**
   - Falls back to rule-based system if Gemini fails
   - Graceful degradation if API key is missing
   - User-friendly error messages

## Troubleshooting

### Chatbot not responding with AI

1. **Check API Key**
   - Verify `GEMINI_API_KEY` is set in environment
   - Check `.env` file is loaded (use `python-dotenv`)
   - Restart Flask application after setting environment variable

2. **Check Console Logs**
   - Look for error messages in Flask logs
   - Check browser console for frontend errors

3. **Verify Package Installation**
   ```bash
   pip list | grep google-generativeai
   ```
   Should show `google-generativeai==0.3.2`

### Responses seem generic or incorrect

- The chatbot only knows about data in your database
- If resources aren't in the database, Gemini won't know about them
- Make sure you have seeded resources using `flask seed-resources`

### API Rate Limits

- Google Gemini has rate limits on free tier
- If you hit rate limits, the system will fall back to rule-based responses
- Consider upgrading your Gemini API plan for production use

## Advanced Configuration

### Adjusting Context Size

In `src/services/gemini_service.py`, you can modify:
- `resources[:50]` - Number of resources included in context
- `upcoming[:10]` - Number of bookings included
- `recent_reviews[:20]` - Number of reviews included

**Note:** Larger context = more tokens = higher API costs

### Changing Model Parameters

In `gemini_service.py`, the `generation_config` can be adjusted:
```python
generation_config={
    "temperature": 0.7,  # Lower = more focused, Higher = more creative
    "top_p": 0.8,
    "top_k": 40,
    "max_output_tokens": 1024,  # Maximum response length
}
```

### Disabling Gemini

To use only the rule-based system:
- Set `use_gemini: false` in the frontend request
- Or don't set `GEMINI_API_KEY` (system will auto-fallback)

## Support

For issues or questions:
1. Check Flask application logs
2. Verify API key is correct
3. Ensure database has resources seeded
4. Review this documentation

---

**Last Updated:** Integration completed with strict internal-only data configuration.


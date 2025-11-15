# MyCampus Resource Portal

Modern Flask application for managing innovative campus resources, bookings, and collaboration workflows.

## Features

- **User auth** with roles (student, staff, admin) and email validation
- **Resource catalog** with advanced search, lifecycle states, image/equipment metadata, and dark/light theme toggle
- **Booking workflow** supporting recurrence, approvals, calendar/my-bookings views, and threaded messaging
- **Reviews & ratings** after completed visits with aggregate badges on listings
- **Admin console** to manage users, resources, bookings, and moderate reviews

## Prerequisites

- Python 3.11+ (tested with 3.13)
- Virtualenv (recommended)
- SQLite (default) or another DB via `DATABASE_URL`

## Local Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install --upgrade pip # this is optional
pip install -r requirements.txt
# You can run python3 run.py or python run.py after installing all the requirements and the app should boot up
```

Create a `.env` (or export variables) for secrets and DB URI if needed:

```
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=dev-secret
DATABASE_URL=sqlite:///app.db
MAIL_SERVER=localhost  # optional for email notifications
```

## Database

The default SQLite database file is `app.db`. For schema changes use Flask-Migrate:

```bash
flask db init        # first time only
flask db migrate -m "Describe change"
flask db upgrade
```

If you start fresh you can also delete `app.db` and run `flask db upgrade` to recreate tables.

## Running the App

```bash
source .venv/bin/activate
flask run  # or python run.py
```

Visit http://127.0.0.1:5000/.

## AI Integration

### Overview

The MyCampus Resource Portal features an AI-enhanced resource concierge powered by Google Gemini AI. This intelligent assistant helps users discover resources, manage bookings, and navigate the platform through natural language interactions.

### AI-Enhanced Features

#### 1. Resource Concierge Assistant

The AI-powered assistant provides:
- **Natural Language Queries:** Users can ask questions in plain English (e.g., "Find me a study room with a projector")
- **Context-Aware Responses:** The AI understands user's booking history and preferences
- **Intelligent Resource Discovery:** Suggests relevant resources based on user needs
- **Booking Assistance:** Guides users through the booking process
- **Multi-Interface Access:** Available both as a main page and floating mini-assistant

**Location:** `/assistant` (main page) and floating icon (bottom-right corner)

#### 2. Technical Implementation

**Architecture:**
- **Backend Service:** `src/services/gemini_service.py` - Handles Gemini API integration
- **API Endpoint:** `/assistant/api/chat` - Main chat interface
- **Frontend:** `src/views/assistant/assistant.html` - User interface
- **Rule-Based Fallback:** `src/services/assistant_service.py` - Backup when AI unavailable

**Data Sources:**
The AI has access to internal database information only:
- Published resources (title, description, capacity, equipment, location)
- User's booking history (upcoming bookings, past bookings)
- Recent reviews and ratings
- Resource availability information

**Security Configuration:**
- ✅ **No External Internet Access:** Gemini is configured without web search
- ✅ **No External Plugins:** Only internal data sources enabled
- ✅ **API Key Protection:** Keys stored server-side only, never exposed to frontend
- ✅ **Session-Based History:** Chat history stored in server session (not database)
- ✅ **Graceful Fallback:** Automatically falls back to rule-based system if AI unavailable

### Setup Instructions

#### 1. Get a Google Gemini API Key

1. Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the generated API key

#### 2. Configure the API Key

Add to your `.env` file in the project root:

```bash
GEMINI_API_KEY=your_api_key_here
```

#### 3. Verify Setup

1. Start the Flask application: `flask run`
2. Navigate to `/assistant` and log in
3. Type a question in the chat (e.g., "Find me a study room")
4. If configured correctly, you'll see AI-generated responses

**Note:** If the API key is not set, the system automatically falls back to rule-based responses, ensuring the application remains functional.

### Detailed Documentation

For comprehensive technical documentation, see:
- [Gemini Integration Guide](docs/GEMINI_INTEGRATION.md) - Complete technical documentation
- [AI Development Notes](.prompt/dev_notes.md) - Development process and reflections
- [Golden Prompts](.prompt/golden_prompts.md) - High-impact AI interactions

### Ethical Considerations

#### Data Privacy
- **Internal Data Only:** The AI only accesses data from the application's database
- **No External Sharing:** User queries and data are never sent to external services (except Gemini API for processing)
- **Session-Based History:** Chat history is stored in server sessions, not persisted to database
- **User Control:** Users can clear chat history at any time

#### Transparency
- **Clear AI Indication:** Users are aware when AI is being used
- **Fallback Visibility:** System clearly indicates when using rule-based fallback
- **Error Handling:** Transparent error messages when AI is unavailable

#### Bias Mitigation
- **Structured Data:** AI responses are grounded in structured database queries
- **Rule-Based Validation:** Rule-based system validates and structures AI responses
- **Consistent Responses:** Fallback ensures consistent user experience regardless of AI availability

#### Responsible AI Use
- **Purpose-Limited:** AI is used only for user assistance, not for decision-making
- **Human Oversight:** All bookings and resource management require human approval
- **Audit Trail:** All AI interactions are logged for review and improvement

### Technical Overview

#### Request Flow

1. **User Input:** User types query or clicks quick action
2. **Context Building:** System queries database for relevant information
3. **AI Processing:** Query + context sent to Gemini API
4. **Response Generation:** AI generates natural language response
5. **Structured Data:** Rule-based system extracts resources and actions
6. **Combined Response:** AI text + structured data returned to frontend
7. **Display:** User sees AI response with interactive resource cards

#### Performance Considerations

- **Context Size:** Limited to 50 resources, 10 bookings, 20 reviews to manage token costs
- **Caching:** Chat history maintained in session (last 10 messages)
- **Rate Limiting:** Graceful handling of API rate limits with fallback
- **Response Time:** Average response time < 2 seconds

#### Cost Management

- **Token Optimization:** Context is carefully curated to minimize tokens
- **Fallback Strategy:** Rule-based system reduces API calls
- **Session Management:** Limited chat history prevents excessive context

### Future Enhancements

Potential improvements for the AI system:
- **Predictive Booking:** AI-powered suggestions based on user patterns
- **Natural Language Booking:** "Book me a room tomorrow at 2pm" style commands
- **Advanced Analytics:** AI-driven insights into resource usage
- **Multi-Language Support:** Expand to support multiple languages
- **Voice Interface:** Voice-activated assistant for accessibility

### Admin Access

1. Register a user.
2. Promote the user via the Admin → Users screen (requires one admin) or manually update the `users` table.
3. Admins/staff can visit `/admin` for dashboards plus dedicated pages for users, resources, bookings, and reviews.

## Tests

Add tests under `tests/` and run:

```bash
pytest
```

## Project Structure Highlights

- `src/controllers` – Flask blueprints (auth, resources, bookings, messages, reviews, admin)
- `src/forms` – WTForms definitions used across the UI
- `src/services` – business logic (booking workflow, notifications, ratings)
- `src/views` – Jinja templates (Bootstrap 5 + custom glassmorphism styles)

## Local Runbook

1. **Install dependencies:** `pip install -r requirements.txt`
2. **Apply DB migrations:** `flask db upgrade`
3. **Seed data (optional):** use Flask shell to create users/resources
4. **Start server:** `flask run`
5. **Promote an admin:** via Admin → Users or direct DB update
6. **Verify subsystems:** bookings (with approvals), messaging threads, review submissions, and admin moderation.

For troubleshooting use `flask shell` and inspect logs in the terminal. Notifications fall back to console logging if mail isn’t configured.

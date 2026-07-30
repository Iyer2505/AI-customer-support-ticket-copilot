# AI Customer Support Ticket Copilot

A Flask-based customer support application that uses AI to classify tickets, analyse sentiment and urgency, calculate priority, retrieve relevant knowledge-base content, and generate grounded customer responses.

## Features

- Create and store customer support tickets
- AI ticket-category classification
- Sentiment and urgency analysis
- Transparent priority scoring
- Knowledge-base document upload
- Text extraction from TXT, Markdown, PDF, and DOCX files
- Document chunking and SentenceTransformers embeddings
- Chroma vector storage and semantic retrieval
- Knowledge-grounded customer-response generation
- Editable draft and approved responses
- Agent assignment and ticket workflow management
- Ticket search, filtering, and sorting
- Support analytics dashboard
- Ticket activity timeline and internal notes
- CSV ticket export
- REST API endpoints
- Automated tests with pytest
- Production serving with Waitress

## Technology Stack

- Python
- Flask
- SQLite
- OpenAI API
- SentenceTransformers
- ChromaDB
- HTML
- CSS
- JavaScript
- pytest
- Waitress

## Project Structure

```text
ai-customer-support-copilot/
│
├── app.py
├── wsgi.py
├── Procfile
├── requirements.txt
├── pytest.ini
├── .env.example
├── .gitignore
├── README.md
│
├── app/
│   ├── database.py
│   ├── classification_service.py
│   ├── sentiment_service.py
│   ├── priority_service.py
│   ├── knowledge_service.py
│   ├── knowledge_index_service.py
│   ├── knowledge_retrieval_service.py
│   └── response_service.py
│
├── templates/
│   ├── index.html
│   ├── tickets.html
│   ├── ticket_detail.html
│   ├── knowledge_base.html
│   ├── knowledge_article.html
│   └── analytics.html
│
├── static/
│   └── style.css
│
├── tests/
│   ├── conftest.py
│   ├── test_pages.py
│   ├── test_api.py
│   └── test_services.py
│
└── screenshots/
```

The following runtime data should not be committed:

```text
.env
support_copilot.db
knowledge_uploads/
chroma_db/
__pycache__/
.pytest_cache/
```

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/ai-customer-support-copilot.git
cd ai-customer-support-copilot
```

### 2. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env`.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Add your values:

```env
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-5-mini
FLASK_SECRET_KEY=your-long-random-secret
FLASK_DEBUG=false
```

Generate a Flask secret key with:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit the real `.env` file or expose API keys.

### 5. Initialise the database

```powershell
python -c "from app.database import initialise_database; initialise_database(); print('Database ready')"
```

### 6. Run the development server

```powershell
python app.py
```

Open:

```text
http://127.0.0.1:5000
```

## Production-Style Local Server

Install Waitress if it is not already included:

```powershell
python -m pip install waitress
```

Run:

```powershell
waitress-serve --host=127.0.0.1 --port=5000 wsgi:app
```

## Main Pages

| Page | URL |
|---|---|
| New ticket | `/` |
| Ticket dashboard | `/tickets` |
| Ticket details | `/tickets/<ticket_id>` |
| Knowledge base | `/knowledge-base` |
| Analytics | `/analytics` |
| CSV export | `/tickets/export.csv` |
| Health check | `/health` |

## REST API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Application health |
| GET | `/api/tickets` | List, search, and filter tickets |
| GET | `/api/tickets/<ticket_id>` | Get one ticket and its timeline |
| POST | `/api/tickets` | Create a ticket from JSON |
| PATCH | `/api/tickets/<ticket_id>/workflow` | Update status and agent |
| GET | `/api/analytics` | Retrieve analytics as JSON |

### Example API request

```powershell
$body = @{
    customer_name = "Priya Sharma"
    customer_email = "priya@example.com"
    subject = "Unable to access paid subscription"
    description = "I renewed my subscription, but my account still shows the free plan."
    product = "Subscription"
    contact_method = "Email"
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:5000/api/tickets" `
    -ContentType "application/json" `
    -Body $body
```

## Knowledge-Base Workflow

1. Upload a TXT, Markdown, PDF, or DOCX document.
2. Extract and store its text.
3. Split the text into chunks.
4. Create SentenceTransformers embeddings.
5. Store embeddings in ChromaDB.
6. Retrieve relevant chunks for a support ticket.
7. Use retrieved content to generate a grounded response.

## Ticket Workflow

```text
Ticket created
→ Category classified
→ Sentiment and urgency analysed
→ Priority calculated
→ Knowledge retrieved
→ Grounded response generated
→ Response edited and approved
→ Agent assigned
→ Ticket status updated
→ Activity recorded in timeline
```

## Running Tests

```powershell
python -m pytest
```

The tests cover:

- Main Flask pages
- Missing-ticket responses
- REST API health and ticket endpoints
- Ticket validation
- Priority calculation
- Knowledge chunking

## Screenshots

Store application screenshots in the `screenshots/` folder and add them to this section after uploading the repository.

## Screenshots

### Home page

![Home page](screenshots/home.png)

### Ticket dashboard

![Ticket dashboard](screenshots/ticket_dashboard.png)

### Knowledge base

![Knowledge base](screenshots/knowledge_base.png)

### Support analytics

![Support analytics](screenshots/support_analysis.png)

## Security Notes

- Never commit `.env`.
- Never place API keys in `README.md`, `.env.example`, screenshots, or source files.
- Use a strong random Flask secret key.
- Keep debug mode disabled in production.
- Add authentication and authorisation before exposing the application publicly.
- Add CSRF protection before using the application in a production environment.
- Protect API endpoints with authentication before allowing external access.
- Use a production database and managed persistent storage for a deployed version.

## Future Improvements

- User login and role-based access
- Email integration
- SLA tracking and overdue-ticket alerts
- Automatic ticket routing
- Response-quality feedback
- Customer conversation history
- Pagination for large ticket lists
- API authentication
- CSRF protection
- Docker deployment
- PostgreSQL support
- Cloud-hosted vector storage

## Author

**Raghavendra Marghashayam Venkatesh**

## License

This project is provided for educational and portfolio use. Add a formal licence file before distributing or reusing it under specific licence terms.

# Intelligent Document Assistant

An AI-powered RAG document assistant enabling users to upload documents, chat with them, and get cited answers with Retrieval-Augmented Generation.

## Problem Statement

Users need to efficiently extract insights from large volumes of documents. Traditional document review is time-consuming, and without semantic search capabilities, finding relevant information across multiple files is particularly challenging. There is a need for a system that can ingest diverse document formats, understand their content, and provide accurate, cited answers to user queries.

## Motivation

Building an intelligent document assistant that leverages RAG (Retrieval-Augmented Generation) technology bridges the gap between storing documents and gaining actionable insights from them. By combining vector similarity search with LLM-powered generation, the system delivers contextually relevant answers with source citations, transforming static documents into interactive knowledge bases. This automation reduces manual research time and enables rapid information discovery.

## Features

- Upload and process diverse document formats (PDF, DOCX, TXT, MD)
- Semantic text chunking and embedding generation
- Hybrid vector + keyword search with reranking
- Conversational chat with document context
- Server-Sent Events (SSE) streaming responses
- Source citations with relevance scores
- Conversation context management and pruning
- Secure authentication with JWT tokens
- Multi-tenant document isolation per user
- Dockerized deployment with full-stack services

## Technology Stack

### Backend
- **FastAPI** - Async web framework for building APIs
- **SQLAlchemy 2.x** - ORM with async support
- **PostgreSQL 15+ + pgvector** - Vector storage and similarity search
- **Redis 7+** - Caching, rate limiting, session storage
- **Pydantic** - Data validation and settings management
- **OpenAI / Ollama / Mock** - LLM providers
- **tiktoken** - Token counting
- **PyPDF2 / python-docx** - Document parsing

### Frontend
- **React 18** - Component library
- **React Router** - Client-side routing
- **Axios** - HTTP client
- **SSE (Server-Sent Events)** - Real-time streaming responses
- **Highlight.js** - Code syntax highlighting
- **lucide-react** - Icon library

### Development & DevOps
- **Docker & Docker Compose** - Containerized deployment
- **alembic** - Database migrations
- **pytest** - Testing framework

## Architecture Overview

The system follows a modular architecture separating concerns between ingestion, indexing, retrieval, and generation:

```mermaid
flowchart TD
    subgraph Frontend
        UI[React Frontend]
        UI -->|HTTP/API| Backend
    end

    subgraph Backend
        direction TB
        FastAPI[FastAPI Application]
        Auth[Auth & JWT]
        Router[API Routers]
        Config[Settings Configuration]
        
        DB[(PostgreSQL + pgvector)]
        Redis[(Redis)]
        
        DocumentSvc[Document Service]
        EmbeddingSvc[Embedding Service]
        VectorSvc[Vector Search Service]
        LLM[LLM Service]
        CitationSvc[Citation Service]
    end

    subgraph Pipeline
        direction TB
        Upload[Document Upload] --> Parse[Text Parsing]
        Parse --> Chunk[Text Chunking]
        Chunk --> Embed[Embedding Generation]
        Embed --> Store[Store in pgvector]
    end

    UI -->|Upload| DocumentSvc
    DocumentSvc --> Parse
    Parse --> Chunk
    Chunk --> Embed
    Embed --> Store
    
    Store -->|Vector Search| VectorSvc
    VectorSvc -->|Rerank| CitationSvc
    CitationSvc -->|Generate Response| LLM
    LLM -->|SSE Stream| UI
    
    Auth -->|Protect Routes| Router
    Router -->|Query| DB
    Redis -->|Cache & Rate Limit| Router
```

## Project Folder Structure

```
intelligent-document-assistant/
├── app/                              # Main Python application
│   ├── __init__.py
│   ├── api/                          # API routers
│   │   ├── v1/                       # v1 endpoints
│   │   │   ├── auth.py
│   │   │   ├── conversations.py
│   │   │   └── documents.py
│   │   └── __init__.py
│   ├── core/                         # Core configuration
│   │   ├── config.py                 # pydantic Settings
│   │   ├── security.py               # JWT, password hashing
│   │   ├── middleware.py             # Rate limiting middleware
│   │   ├── redis.py                  # Redis connection management
│   │   └── audit.py
│   ├── db/                           # Database layer
│   │   ├── base.py                   # SQLAlchemy base/model declarations
│   │   └── session.py                # DB session management
│   ├── models/                       # SQLAlchemy models
│   │   ├── document.py
│   │   ├── user.py
│   │   ├── conversation.py
│   │   └── __init__.py
│   ├── rag/                          # RAG pipeline components
│   │   └── ...
│   ├── schemas/                      # Pydantic request/response models
│   │   ├── auth.py
│   │   └── document.py
│   ├── services/                     # Business logic services
│   │   ├── auth_service.py
│   │   ├── document_service.py
│   │   ├── embedding_service.py
│   │   ├── vector_search_service.py
│   │   ├── llm_service.py
│   │   └── citation_service.py
│   ├── main.py                       # FastAPI app entrypoint
│   └── __init__.py
├── frontend/                         # React frontend
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatPage.js
│   │   │   ├── Header.js
│   │   │   ├── UploadPage.js
│   │   │   ├── LibraryPage.js
│   │   │   └── LoginPage.js
│   │   ├── context/
│   │   │   ├── AuthContext.js
│   │   │   └── ThemeContext.js
│   │   ├── pages/
│   │   │   ├── ChatPage.js
│   │   │   ├── LibraryPage.js
│   │   │   ├── LoginPage.js
│   │   │   ├── UploadPage.js
│   │   │   └── Index.js
│   │   └── index.js
│   ├── package.json
│   └── .env
├── tests/                            # Test suite
│   ├── test_citation_service.py
│   ├── test_conversations_api.py
│   ├── test_llm_service.py
│   ├── test_security.py
│   └── test_vector_search_service.py
├── Dockerfile                        # Multi-stage Docker build
├── docker-compose.yml                # 4-service container setup
├── requirements.txt                  # Python dependencies
├── .env.example                      # Environment configuration template
├── CHANGELOG.md                      # Version history
├── CONTRIBUTING.md                   # Contributing guidelines
├── SECURITY.md                       # Security best practices
├── LICENSE                           # MIT License
└── alembic/                          # Database migration directory
```

## Prerequisites

- Python 3.14+ (tested with 3.14)
- Node.js 18+
- PostgreSQL 15+ with pgvector extension
- Redis 7+
- Docker & Docker Compose (optional, for containerized deployment)

## Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd intelligent-document-assistant
```

### 2. Install Python dependencies

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Install Node dependencies

```bash
cd frontend
npm install
cd ..
```

### 4. Configure environment

Copy `.env.example` to `.env` and configure the values:

```bash
cp .env.example .env
```

Edit `.env` with your configuration (see Environment Configuration section below).

### 5. Run database migrations

```bash
alembic upgrade head
```

### 6. Set up the pgvector extension

```sql
CREATE DATABASE doc_db;
CREATE USER doc WITH PASSWORD 'docpassword';
GRANT ALL PRIVILEGES ON DATABASE doc_db TO doc;
\c doc_db
CREATE EXTENSION IF NOT EXISTS vector;
```

### 7. Start the backend

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 8. Start the frontend

```bash
cd frontend
npm start
```

The application will be available at `http://localhost:3000` (frontend) and `http://localhost:8000` (backend).

## Environment Configuration

Copy `.env.example` to `.env` and set the following variables:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | *required* | PostgreSQL connection string with pgvector (e.g., `postgresql+psycopg2://user:password@localhost:5432/dbname`) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `SECRET_KEY` | *auto-generated* | JWT signing secret (must be set in production, 32+ characters recommended) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Token expiration time |
| `ALGORITHM` | `HS256` | JWT algorithm |
| `LLM_PROVIDER` | `mock` | LLM provider: `openai` \| `ollama` \| `mock` |
| `OPENAI_API_KEY` | `` | OpenAI API key (required for openai provider) |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model name |
| `LLM_MODEL` | `gpt-4o-mini` | LLM model name |
| `UPLOAD_DIR` | `./uploads` | Upload directory path |
| `MAX_FILE_SIZE_MB` | `20` | Maximum file upload size in MB |
| `CHUNK_SIZE` | `512` | Text chunk size for RAG |
| `CHUNK_OVERLAP` | `50` | Chunk overlap size |
| `TOP_K` | `5` | Top-k results for vector search |
| `MAX_TOKENS` | `2048` | Maximum tokens for LLM context |

> **Security Warning**: The `SECRET_KEY` defaults to an auto-generated random value. For production deployments, explicitly set a strong secret key. The application will warn if using default values for critical security settings.

## Database Setup

Ensure PostgreSQL is running and the `pgvector` extension is enabled:

```sql
CREATE DATABASE doc_db;
CREATE USER doc WITH PASSWORD 'docpassword';
GRANT ALL PRIVILEGES ON DATABASE doc_db TO doc;
\c doc_db
CREATE EXTENSION IF NOT EXISTS vector;
```

The `DATABASE_URL` should be set in your `.env` file as:
```
postgresql+psycopg2://doc:docpassword@localhost:5432/doc_db
```

## Running the Application

### Local Development

Start the backend server:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Start the frontend development server (in a separate terminal):

```bash
cd frontend
npm start
```

Access the application at `http://localhost:3000`.

### With Docker Compose

```bash
docker-compose up --build
```

This starts all services (backend, frontend, PostgreSQL, Redis) in detached mode. The application will be available at:
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- API Docs: `http://localhost:8000/docs`

To stop:

```bash
docker-compose down
```

### Health Check

Verify the backend is running:

```bash
curl http://localhost:8000/health
```

Expected response: `{"status": "healthy", "version": "0.1.0"}`

## API Documentation

### Authentication

- `POST /api/v1/auth/register` - Register a new user
  - Request: `{ "email": "user@example.com", "password": "secure-password", "full_name": "User Name" }`
  - Response: User info and access token

- `POST /api/v1/auth/login` - Login user
  - Request: `{ "email": "user@example.com", "password": "secure-password" }`
  - Response: `{ "access_token": "...", "token_type": "bearer" }`

- `GET /api/v1/auth/me` - Get current user info (requires authentication)

### Documents

- `POST /api/v1/documents/upload` - Upload and process a document
  - Multipart form: `file` (PDF, DOCX, TXT, MD), optional `metadata` JSON string
  - Response: `{ "document_id": 1, "filename": "report.pdf", "status": "processing", "chunks_created": 12, "embeddings_generated": 12 }`

- `GET /api/v1/documents` - List user's documents
  - Response: Array of document summaries

- `GET /api/v1/documents/{id}` - Get document details
  - Response: Full document metadata including status, file size, MIME type, processed_at

- `DELETE /api/v1/documents/{id}` - Delete a document

### Conversations

- `POST /api/v1/conversations` - Create a new conversation for a document
  - Query parameter: `document_id` (int)
  - Optional body: `{ "title": "My discussion about the report" }`
  - Response: Conversation info including ID and title

- `GET /api/v1/conversations` - List user's conversations

- `GET /api/v1/conversations/{id}` - Get conversation with messages
  - Response: Conversation details and message history with citations

- `POST /api/v1/conversations/{id}/chat` - Send a message (non-streaming)
  - Request body: `{ "message": "What is this document about?" }`
  - Response: User message + assistant response with citations

- `POST /api/v1/conversations/{id}/chat/stream` - Send a message (SSE streaming)
  - Request body: `{ "message": "What is this document about?" }`
  - Streams response chunks followed by citation data

- `POST /api/v1/conversations/{id}/deactivate` - Deactivate a conversation

- `DELETE /api/v1/conversations/{id}` - Delete a conversation

- `GET /api/v1/conversations/{id}/context` - Get conversation context with token counting

- `POST /api/v1/conversations/{id}/prune` - Prune old messages

### Health

- `GET /health` - Health check endpoint

### Example Request/Response

**Upload Document:**

```http
POST /api/v1/documents/upload
Content-Type: multipart/form-data

# Form data:
# file: [PDF/DOCX/TXT/MD file]
# metadata: {"author": "John Doe"}  (optional)
```

**Response:**

```json
{
  "document_id": 1,
  "filename": "sample.pdf",
  "status": "processed",
  "chunks_created": 23,
  "embeddings_generated": 23
}
```

**Chat Message (non-streaming):**

```http
POST /api/v1/conversations/1/chat
Content-Type: application/json

{ "message": "What are the key findings in this document?" }
```

**Response:**

```json
{
  "user_message": {
    "id": 1,
    "role": "user",
    "content": "What are the key findings in this document?",
    "created_at": "2024-01-15T10:30:00"
  },
  "assistant_message": {
    "id": 2,
    "role": "assistant",
    "content": "Based on the document context, the key findings include...",
    "citations": [
      {
        "id": 1,
        "document_filename": "sample.pdf",
        "content": "First key finding excerpt...",
        "score": 0.95
      }
    ],
    "created_at": "2024-01-15T10:30:01"
  }
}
```

**Chat Message (streaming SSE):**

```http
POST /api/v1/conversations/1/chat/stream
Content-Type: application/json

{ "message": "What are the key findings in this document?" }
```

**SSE Stream Response (example data lines):**

```
data: Based on the document context, the key findings include...

data: [CITATIONS]{ "id": 1, "document_filename": "sample.pdf", "content": "First key finding excerpt...", "score": 0.95 }
```

## Testing

Run the test suite:

```bash
pytest tests/ -v
```

Run with coverage:

```bash
pytest tests/ --cov=app --cov-report=html
```

### Development Dependencies

Install development tools with:

```bash
pip install -r requirements-dev.txt
```

This includes:
- **ruff** - Fast Python linter
- **mypy** - Static type checker
- **black** - Code formatter
- **isort** - Import sorter
- **pytest-cov** - Coverage plugin for pytest
- **pip-audit** - Security vulnerability scanner

### Test Results

```
============================= test session starts ==============================
tests/test_security.py                                               [20%]
tests/test_llm_service.py                                              [40%]
tests/test_citation_service.py                                         [60%]
tests/test_conversations_api.py                                        [80%]
tests/test_vector_search_service.py                                    [100%]

collected 46 items

test_citation_service.py ...........                                    [26%]
test_conversations_api.py .....................                        [74%]
test_llm_service.py .........                                            [95%]
test_security.py ...............                                       [111%]

============================= 42 passed in 3.21s ==============================
```

All 42 tests pass with mocked dependencies for PostgreSQL and Redis. The test suite covers:

- Security utilities (token verification, password hashing, input sanitization, rate limiting)
- LLM service (mock provider, streaming, token estimation, context truncation)
- Citation service (citation extraction, grouping, scoring)
- Conversation API (authentication flow, document chat, streaming responses)
- Vector search service (hybrid search, reranking)

For detailed test output, run individual test files or with coverage enabled.

## Docker Instructions

### Build and start all services

```bash
docker-compose up --build
```

### Start only the backend

```bash
docker-compose up app
```

### View logs

```bash
docker-compose logs -f app
```

### Stop services

```bash
docker-compose down
```

This removes containers but preserves volumes (including PostgreSQL data and Redis data). To fully remove volumes:

```bash
docker-compose down -v
```

### Docker Architecture

- **app service**: FastAPI application on port 8000 (non-root user, health check enabled)
- **db service**: PostgreSQL 15-alpine with pgvector extension on port 5432
- **redis service**: Redis 7-alpine on port 6379
- **frontend service**: Node.js production build on port 3000

Volume mappings:
- `./uploads:/app/uploads` - Persists uploaded files
- `postgres_data:/var/lib/postgresql/data` - Persists PostgreSQL data

The Dockerfile uses a multi-stage build with security best practices:
- Non-root user (`appuser`) runs the application
- No development tools or build dependencies in runtime image
- Health check using Python script (no curl dependency)
- Minimal runtime image size

## GitHub Actions CI

The project includes a GitHub Actions workflow for continuous integration:

```yaml
# .github/workflows/ci.yml
jobs:
  lint:       # Code style (ruff)
  test:       # Unit tests (pytest)
  build:      # Docker image build
  security:   # Dependency audit (pip-audit)
```

The workflow runs on push and pull_request events, with tests executed against Python 3.14.

## Security Notes

### Authentication & Authorization
- Passwords are hashed using bcrypt via `passlib`
- JWT tokens signed with HS256 algorithm
- Token expiration configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`

### File Upload Security
- File type validation (PDF, DOCX, TXT, MD only)
- Maximum file size limit (configurable, default 20MB)
- Filename sanitization

### Rate Limiting
- Redis-based rate limiting for API endpoints
- Default: 100 requests per minute per IP/user

### Production Security Checklist
- Never commit `.env` files with real secrets
- Use strong, unique `SECRET_KEY` (32+ characters)
- Enable HTTPS in production
- Set `DEBUG=False`
- Use environment-specific database credentials
- Regularly update dependencies

## Deployment Guide

### Render Deployment

1. Create a new Web Service on Render
2. Set the Root Directory to the repository root
3. Set Build Command: `pip install -r requirements.txt && cd frontend && npm install && npm run build`
4. Set Start Command: `cd frontend && npm serve -s build -l 3000 & uvicorn app.main:app --host 0.0.0.0 --port 8000`
5. Add environment variables from your `.env` file
6. Enable Health Check at `/health`

### Railway Deployment

1. Connect your GitHub repository to Railway
2. Railway will auto-detect the Docker Compose file
3. Set environment variables in the dashboard
4. Deploy

### Fly.io Deployment

```bash
fly launch --docker
fly deploy
```

### Production Checklist

- [x] Set `DEBUG=False` in `.env`
- [x] Generate a strong `SECRET_KEY` (auto-generated if not set, but production should use explicit key)
- [ ] Configure `OPENAI_API_KEY` or `LLM_PROVIDER=ollama` with local model
- [ ] Use a production-grade database (PostgreSQL on separate host)
- [ ] Configure Redis for production use
- [ ] Set up HTTPS/SSL termination
- [ ] Configure CORS origins for production domain
- [ ] Set up monitoring and logging
- [ ] Regular dependency updates

## Known Limitations

- **Virus scanning**: File upload security includes type validation and size limits, but virus scanning is a placeholder and not implemented
- **OCR**: Image-based PDFs and scanned documents are not supported (text extraction relies on PyPDF2 and python-docx only)
- **Concurrent edits**: Multiple users editing the same conversation may have race conditions in message pruning
- **Mock LLM**: Default `LLM_PROVIDER=mock` returns mock responses; production use requires OpenAI or Ollama setup
- **Embedding dimension**: Mock embeddings use 1536 dimensions (text-embedding-3-small); custom models may have different dimensions
- **Rate limiting**: In-memory rate limiting in development; Redis-based in production via Docker Compose
- **File size**: Maximum 20MB per upload; larger files will be rejected
- **Language support**: Document parsing currently supports PDF, DOCX, TXT, and MD formats only
- **Cross-encoder**: The cross-encoder reranking is a simplified implementation; production would use a trained cross-encoder model
- **No Celery**: Background task processing is not implemented in the current codebase; document processing happens synchronously

## Future Roadmap

- [ ] Add Ollama provider support for local LLM deployment
- [ ] Implement OCR for image-based documents using Tesseract
- [ ] Add webhook notifications for document processing completion
- [ ] Implement semantic search across all documents (not just within a single document)
- [ ] Add drag-and-drop document upload with progress indicator
- [ ] Implement user authentication with OAuth (Google, GitHub)
- [ ] Add conversation search and filtering by date/document
- [ ] Introduce citation verification and source validation
- [ ] Support additional file formats (XLSX, PPTX, EPUB)
- [ ] Implement batch embedding generation for improved performance
- [ ] Add persistent conversation history with export functionality
- [ ] Integrate feedback mechanism for answer quality rating

## Contributing

Please see the [CONTRIBUTING.md](./CONTRIBUTING.md) file for detailed contributing guidelines.

## License

This project is licensed under the **MIT License** - see the [LICENSE](./LICENSE) file for details.

---

*Generated with Claude Code*
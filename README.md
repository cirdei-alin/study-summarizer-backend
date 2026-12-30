# Study Summarizer — Backend

Backend API for a web application that helps students generate
summaries from their study documents.

Built with Python, FastAPI and PostgreSQL.

## Current functionality

The API manages documents and their files, and generates AI summaries
with Claude (Anthropic):

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Checks that the API responds |
| `GET` | `/api/documents` | Lists all documents |
| `GET` | `/api/documents/{id}` | Returns one document, with its upload date, its text and all its summaries |
| `POST` | `/api/documents/upload` | Uploads a PDF, DOCX or TXT file or a photo (max 10 MB) with a title |
| `GET` | `/api/documents/{id}/file` | Downloads the original file |
| `PATCH` | `/api/documents/{id}` | Updates the title or corrects the extracted text |
| `DELETE` | `/api/documents/{id}` | Deletes a document, its file and its summaries |
| `POST` | `/api/documents/{id}/summarize` | Generates a summary of the chosen type; calling it again regenerates it |

The summarize request body is `{"summaryType": "..."}` (default `concise`).
Each document keeps one summary per type:

| Type | What it generates |
| --- | --- |
| `concise` | 5–8 short points with the main ideas |
| `detailed` | A summary organized in sections, with definitions and examples |
| `exam_questions` | An exam study sheet: up to 9 topics in order of priority, with what to write for each |
| `flashcards` | Up to 15 question–answer cards |
| `simple` | The main ideas explained in plain words, with everyday examples |
| `glossary` | The important terms, in alphabetical order, with definitions |

Photos (JPG, PNG, WebP, HEIC) are read by Claude at upload. The AI can make
mistakes, especially with handwriting, so the text can be corrected with
`PATCH` and `{"extractedText": "..."}`. Older summaries are kept, but they
are returned with `"isOutdated": true` until they are regenerated.

Missing documents return HTTP 404. Invalid input (empty title or text,
unsupported file type, unknown summary type, non-numeric ID) returns
HTTP 422. Files that are damaged, protected by a password or without any
text (such as scanned PDFs) are rejected at upload with HTTP 422, and
nothing is saved. Summarizing a document without a file returns HTTP 400.
If the AI service fails (for example, the credit has run out), the API
returns HTTP 503; a photo that could not be read is not saved.

While a summary is being generated, its type is in the `generating` list of
the document, so the frontend can show it even after a page refresh. A second
request for the same type returns HTTP 409 and does not call the AI again.
The list is kept in memory, so it works with a single server process.

## Development status

Documents are stored in PostgreSQL through SQLAlchemy, and the database
structure is managed with Alembic migrations. Uploaded files are saved
on disk under unique names; deleting a document also deletes its file.
The text is extracted from PDF, DOCX and TXT files at upload, or read
from photos by Claude, and saved. The student can correct it. It is then sent to Claude to generate summaries, which are saved in their own
table. Tables and equations from Word files are kept; equations are
converted to LaTeX. Equations in PDF files may be extracted incorrectly,
and scanned PDFs or images inside PDF and Word files are not read yet.
The React frontend uploads, lists, downloads, edits and deletes documents,
and shows each document's text and summaries on its own page.

Next stages: a clearer design, presentation 1 (M5), then user accounts (M6).

## Architecture

The Study Summarizer consists of two applications:

- **Backend** (this repository) — a REST API built with Python and FastAPI.
  It stores documents, extracts their text and generates summaries with an AI model.
- **Frontend** ([study-summarizer-frontend](https://github.com/cirdei-alin/study-summarizer-frontend))
  — a web interface built with React and Vite.

### Components

```mermaid
flowchart LR
    User[User / browser] --> Frontend[Frontend<br/>React]
    Frontend -->|HTTP / JSON| Backend[Backend API<br/>FastAPI]
    Backend --> DB[(PostgreSQL<br/>documents, summaries)]
    Backend --> Files[File storage<br/>PDF, DOCX, TXT, photos]
    Backend --> AI[AI provider<br/>Claude]
```

| Component | Role | Status |
| --- | --- | --- |
| FastAPI backend | Exposes the REST API | Done: documents and files |
| PostgreSQL + SQLAlchemy | Stores document details and summaries | Done (M1) |
| File storage | Stores uploaded files on disk; Azure Blob Storage after deployment | Done (M2) |
| AI provider | Reads photos and generates summaries with Claude; kept behind one service so the provider can be changed | Done (M3) |
| React frontend | User interface | Done (M4) |

### Main flow: from upload to summary

1. The user uploads a document from the frontend.
2. The backend extracts the text; photos are resized and sent to the AI
   provider to be read. If the file cannot be read, it is rejected.
3. The backend saves the file and creates a database record with the text
   and the status `pending`.
4. On the document page, the user can correct the text, then chooses a
   summary type and requests it.
5. The text is sent to the AI provider with the prompt for that type. The
   database connection is released while the AI works.
6. The summary is saved in the `summaries` table (one per type; requesting
   the same type again replaces it) and the status becomes `summarized`.
7. The frontend shows the summary, with formatted text, tables and formulas.

### Database

```mermaid
erDiagram
    documents ||--o{ summaries : has
    documents {
        int id PK
        string title
        string file_type
        string status
        string stored_name
        text extracted_text
        datetime text_updated_at
    }
    summaries {
        int id PK
        int document_id FK
        string summary_type
        text content
        datetime created_at
    }
```

A document has many summaries, at most one of each type (a unique
constraint on `document_id` and `summary_type`). Deleting a document
also deletes its summaries. `text_updated_at` is set when the text is
corrected; a summary created before that moment is outdated.

### Backend structure

```
app/
  main.py              # creates the FastAPI app, CORS, includes the routers
  database.py          # database connection and sessions
  models.py            # database tables (SQLAlchemy)
  schemas.py           # request and response formats (Pydantic)
  routers/
    documents.py       # /api/documents endpoints
  services/
    storage.py         # saving, finding and deleting uploaded files
    text_extraction.py # extracting text from PDF, DOCX and TXT files
    word_formulas.py   # converting Word equations to LaTeX
    images.py          # preparing photos for the AI (rotation, size, format)
    generating.py      # which summaries are being generated right now
    ai.py              # summary prompts, reading photos, AI providers (fake, Claude)
tests/
  conftest.py          # test fixture: separate test database with sample data
  test_main.py         # document and file API tests
  test_summaries.py    # summary API tests
  test_ai.py           # AI service tests
  test_text_extraction.py  # text extraction tests
  test_word_formulas.py    # Word equation tests
  test_images.py           # photo preparation tests
  test_photo_upload.py     # photo upload tests
  test_text_correction.py  # text correction tests
migrations/
  env.py               # connects Alembic to the models and the database
  versions/            # one file for each change to the database structure
alembic.ini            # Alembic settings
uploads/               # uploaded files (ignored by Git)
```

`models.py` and `schemas.py` will be split into folders when more
tables are added (users, chat, quizzes).

## Project planning

- [Milestones](https://github.com/cirdei-alin/study-summarizer-backend/milestones) — project stages
- [Project board](https://github.com/users/cirdei-alin/projects/4) — to-do list and progress

## Requirements

- Python 3.15 — the version used during development
- PostgreSQL 18
- Git

## Local setup — Windows with Git Bash

### 1. Get the code and install the dependencies

```bash
git clone https://github.com/cirdei-alin/study-summarizer-backend.git
cd study-summarizer-backend
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements-dev.txt
```

### 2. Set up PostgreSQL

1. Install PostgreSQL from https://www.postgresql.org/download/windows/
   (include pgAdmin 4 and the Command Line Tools). Remember the password
   you choose for the `postgres` user.
2. In pgAdmin, create two databases:
   - `study_summarizer` — used by the application
   - `study_summarizer_test` — used only by the automated tests
3. Copy `.env.example` to `.env` and replace `YOUR_PASSWORD` with your
   PostgreSQL password. The `.env` file is ignored by Git.
4. Create the tables by running the database migrations:

```bash
python -m alembic upgrade head
```

### 3. Choose the AI provider

In `.env`, `AI_PROVIDER` chooses who reads the photos and writes the summaries:

- `fake` (default) — a test provider that returns the first lines of the
  text and a fixed text for photos, with no internet connection and no cost
- `claude` — real answers from Claude; also set `ANTHROPIC_API_KEY`
  to an API key from https://platform.claude.com

`CLAUDE_MODEL` can change the model (default: `claude-haiku-5-5`).
The API key must stay only in `.env`, never in code or on GitHub.

## Run the application

From the repository directory, with the virtual environment active:

```bash
python -m uvicorn app.main:app --reload
```

The API runs locally at http://127.0.0.1:8000.

Interactive API documentation is available at:
http://127.0.0.1:8000/docs

To stop the server, press Ctrl+C in the terminal.

## Manual checks

With the server running, test the following requests using `/docs`:

| Request | Expected result |
| --- | --- |
| `GET /health` | HTTP 200 and `{"status":"ok"}` |
| `POST /api/documents/upload` with a title and a TXT file | HTTP 201 and the new document ID |
| `GET /api/documents` | HTTP 200 and the list of documents |
| `POST /api/documents/{id}/summarize` with `{"summaryType": "flashcards"}` | HTTP 200 and the generated summary |
| `GET /api/documents/{id}` | HTTP 200, the document and its summaries |
| `PATCH /api/documents/{id}` with `{"title": "New title"}` | HTTP 200 and the updated document |
| `PATCH /api/documents/{id}` with `{"extractedText": "Corrected text"}` | HTTP 200; the older summaries have `"isOutdated": true` |
| `DELETE /api/documents/{id}` | HTTP 200 and a confirmation message |
| `GET /api/documents/999` | HTTP 404 and `{"detail":"Document not found"}` |

## Database migrations

The database structure is managed with Alembic. After changing
`app/models.py`, create and apply a migration:

```bash
python -m alembic revision --autogenerate -m "Describe the change"
python -m alembic upgrade head
```

Always read the generated file in `migrations/versions/` before applying it.

## Automated tests

```bash
python -m pytest
```

The tests run against the separate `study_summarizer_test` database.
Before each test, a fixture creates the tables and adds two sample
documents; after the test, the tables are dropped, so every test starts
from the same state.

They cover listing, reading, updating and deleting documents, uploading
and downloading files, text extraction, Word equations, photos, text
correction, summaries (every type, one per type, regeneration, requests
made at the same time, AI failures), validation errors (HTTP 422), files that are too large (HTTP 413), missing documents (HTTP 404) and CORS.

The tests never call the real AI: the fixture sets `AI_PROVIDER=fake`,
so running them costs no credit.

## Continuous integration

On every push and pull request to `main`, GitHub Actions uses its own
PostgreSQL service container to:

1. apply all the migrations to an empty database;
2. check that the migrations match `app/models.py`, so a forgotten
   migration is found immediately;
3. run the tests.

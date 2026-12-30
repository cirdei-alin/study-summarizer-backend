from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.routers import documents

app = FastAPI(title="The Study Summarizer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)


@app.exception_handler(DataError)
def handle_invalid_data(request, error):
    """PostgreSQL a refuzat o valoare, de exemplu un id prea mare."""
    return JSONResponse(status_code=422, content={"detail": "The data is not valid"})


@app.get("/health")
def health():
    return {"status": "ok"}
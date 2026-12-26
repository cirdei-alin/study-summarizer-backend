import os

import anthropic
from dotenv import load_dotenv

load_dotenv()

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")
MAX_TEXT_LENGTH = 200_000  # caractere, cam 50.000 de tokeni
MAX_SUMMARY_TOKENS = 8000
AI_TIMEOUT = 100  # secunde

PROMPTS = {
    "concise": (
        "Fă un rezumat concis al cursului de mai jos, "
        "în 5-8 puncte scurte, cu ideile cele mai importante."
    ),
    "detailed": (
        "Fă un rezumat detaliat al cursului de mai jos, "
        "organizat pe secțiuni cu titluri, cu definițiile și exemplele importante."
    ),
    "exam_questions": (
        "Scrie 5-10 întrebări care ar putea apărea la examen din cursul de mai jos. "
        "Sub fiecare întrebare scrie un răspuns scurt și corect."
    ),
    "flashcards": (
        "Fă 10-15 flashcards din cursul de mai jos, pentru învățat. "
        "Fiecare flashcard are forma: **Întrebare:** ... apoi **Răspuns:** ... "
        "(răspunsul să fie scurt). Lasă un rând gol după fiecare întrebare "
        "și după fiecare răspuns."
    ),
    "simple": (
        "Explică pe înțelesul oricui ideile principale din cursul de mai jos, "
        "ca pentru cineva care nu a mai auzit de subiect. "
        "Folosește cuvinte simple și exemple din viața de zi cu zi."
    ),
    "glossary": (
        "Fă un glosar cu termenii importanți din cursul de mai jos, "
        "în ordine alfabetică. Pentru fiecare termen scrie o definiție scurtă și clară."
    ),
}

INTRO = (
    "Ești un asistent care ajută studenții să învețe. Răspunde în limba română. "
    "Scrie toate formulele în LaTeX, între $$ și $$, chiar și în interiorul "
    "unei propoziții. Pune formulele importante singure, cu $$ pe rânduri separate. "
    "Dacă o formulă lipsește din textul cursului, spune că lipsește "
    "și nu o completa din cunoștințele tale. "
)


class SummaryError(Exception):
    pass


def summarize(text: str, summary_type: str) -> str:
    provider = os.getenv("AI_PROVIDER", "fake")

    if provider == "fake":
        return summarize_fake(text, summary_type)
    if provider == "claude":
        return summarize_with_claude(text, summary_type)

    raise SummaryError(f"Unknown AI provider: {provider}")


def summarize_fake(text: str, summary_type: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    line_count = 5 if summary_type == "concise" else 15
    points = [f"- {line}" for line in lines[:line_count]]
    return "[Rezumat de test, generat fără AI]\n" + "\n".join(points)


def summarize_with_claude(text: str, summary_type: str) -> str:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise SummaryError("ANTHROPIC_API_KEY is not set")

    prompt = f"{INTRO}{PROMPTS[summary_type]}\n\nCursul:\n{text[:MAX_TEXT_LENGTH]}"

    try:
        client = anthropic.Anthropic(
            api_key=api_key, timeout=AI_TIMEOUT, max_retries=1
        )
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=MAX_SUMMARY_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.APIError as error:
        raise SummaryError("The AI service is not available") from error

    summary = "".join(block.text for block in response.content if block.type == "text")
    if not summary:
        raise SummaryError("The AI service returned an empty summary")

    summary = summary.strip()
    if len(text) > MAX_TEXT_LENGTH:
        summary += "\n\n*Notă: documentul este foarte lung, am folosit doar prima parte.*"
    if response.stop_reason == "max_tokens":
        summary += "\n\n*Notă: rezumatul a ieșit prea lung și este incomplet.*"

    return summary

import os

import anthropic
from dotenv import load_dotenv

load_dotenv()

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")
MAX_TEXT_LENGTH = 200_000  # caractere, cam 50.000 de tokeni
MAX_SUMMARY_TOKENS = 2000

PROMPTS = {
    "concise": (
        "Ești un asistent care ajută studenții să învețe. "
        "Fă un rezumat concis al cursului de mai jos, în limba română, "
        "în 5-8 puncte scurte, cu ideile cele mai importante."
    ),
    "detailed": (
        "Ești un asistent care ajută studenții să învețe. "
        "Fă un rezumat detaliat al cursului de mai jos, în limba română, "
        "organizat pe secțiuni cu titluri, cu definițiile și exemplele importante."
    ),
}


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

    prompt = f"{PROMPTS[summary_type]}\n\nCursul:\n{text[:MAX_TEXT_LENGTH]}"

    try:
        client = anthropic.Anthropic(api_key=api_key)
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

    return summary.strip()
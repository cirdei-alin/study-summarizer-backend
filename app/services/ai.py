import base64
import os
import re

import anthropic
from dotenv import load_dotenv

load_dotenv()

CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-haiku-5-5")
MAX_TEXT_LENGTH = 200_000  # caractere, cam 50.000 de tokeni
MAX_ANSWER_TOKENS = 8000
AI_TIMEOUT = 100  # secunde
NO_TEXT = "FARA_TEXT"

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
        "Fă o fișă de pregătire pentru examen din cursul de mai jos: cel mult 9 "
        "subiecte, mai puține dacă textul e scurt. Pune-le în două secțiuni, cu "
        "exact aceste titluri: „## Esențial”, cu cel mult 4 subiecte pe care cursul "
        "insistă cel mai mult, apoi „## Bine de știut”. "
        "Fără alt titlu, introducere sau încheiere; sari peste o secțiune goală. "
        "Fiecare subiect are un titlu „### ” cu o cerință ca la examen, care cere o "
        "explicație, o comparație, o demonstrație sau un exercițiu, nu doar o "
        "definiție. Sub titlu pune 2-4 puncte scurte cu ce trebuie să scrie "
        "studentul ca să ia punctajul, cu cuvintele-cheie îngroșate. "
        "Folosește doar ce se află în text și nu repeta aceeași idee."
    ),
    "flashcards": (
        "Fă cel mult 15 flashcards din cursul de mai jos, pentru învățat, mai puține "
        "dacă textul e scurt. Pune doar întrebări al căror răspuns se află în text "
        "și nu repeta aceeași idee. "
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
    "Nu te oferi să adaugi sau să continui ceva: studentul nu îți poate răspunde. "
)


READING_PROMPT = (
    "Transcrie exact textul din această imagine, în limba în care este scris. "
    "Nu rezuma, nu explica și nu corecta nimic: păstrează greșelile și ortografia "
    "veche, de exemplu „avînd”. Dacă textul se termină brusc, oprește-te acolo "
    "și nu continua propoziția. Unde nu poți citi, scrie [necitibil]. "
    "Descrie schemele și desenele pe scurt, între paranteze drepte. "
    "Scrie toate formulele în LaTeX, între $$ și $$. "
    "Ignoră numărul paginii și elementele telefonului, ca ora sau bateria. "
    f"Dacă imaginea nu conține text, răspunde doar cu {NO_TEXT}."
)


class AIError(Exception):
    pass


def summarize(text: str, summary_type: str) -> str:
    if get_provider() == "fake":
        return summarize_fake(text, summary_type)

    prompt = f"{INTRO}{PROMPTS[summary_type]}\n\nCursul:\n{text[:MAX_TEXT_LENGTH]}"
    summary, was_cut = ask_claude(prompt)

    if len(text) > MAX_TEXT_LENGTH:
        summary += "\n\n*Notă: documentul este foarte lung, am folosit doar prima parte.*"
    if was_cut:
        summary += "\n\n*Notă: rezumatul a ieșit prea lung și este incomplet.*"
    return summary


def summarize_fake(text: str, summary_type: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    line_count = 5 if summary_type == "concise" else 15
    points = [f"- {line}" for line in lines[:line_count]]
    return "[Rezumat de test, generat fără AI]\n" + "\n".join(points)


def read_image(image: bytes) -> str:
    """Întoarce textul dintr-o poză JPEG sau un text gol, dacă poza nu are text."""
    if get_provider() == "fake":
        return "[Text de test, citit fără AI]"

    picture = {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": base64.b64encode(image).decode(),
        },
    }
    text, was_cut = ask_claude([picture, {"type": "text", "text": READING_PROMPT}])

    if NO_TEXT in text:
        return ""
    if was_cut:
        text += "\n\n[Textul a fost prea lung și este incomplet.]"
    return text


def get_provider() -> str:
    provider = os.getenv("AI_PROVIDER", "fake")
    if provider not in ("fake", "claude"):
        raise AIError(f"Unknown AI provider: {provider}")
    return provider


def ask_claude(content: str | list) -> tuple[str, bool]:
    """Trimite o cerere la Claude. Întoarce răspunsul și dacă a fost tăiat."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise AIError("ANTHROPIC_API_KEY is not set")

    try:
        client = anthropic.Anthropic(
            api_key=api_key, timeout=AI_TIMEOUT, max_retries=1
        )
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=MAX_ANSWER_TOKENS,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.APIError as error:
        raise AIError("The AI service is not available") from error

    answer = "".join(block.text for block in response.content if block.type == "text")
    if not answer.strip():
        raise AIError("The AI service returned an empty answer")

    return use_double_dollars(answer.strip()), response.stop_reason == "max_tokens"


def use_double_dollars(text: str) -> str:
    """Claude scrie uneori $x$ în loc de $$x$$, iar pagina desenează doar $$x$$."""
    # Un $ lipit după o cifră este un preț: „costă 5$, iar 7$ altul”.
    return re.sub(r"(?<![\$\d])\$(?![\s$])([^$\n]+?)(?<!\s)\$(?![\d$])", r"$$\1$$", text)

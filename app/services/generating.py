"""Ține minte ce rezumate se fac chiar acum."""

from threading import Lock

# shortcut: lista stă în memorie, deci e corectă cu un singur proces de server;
# dacă pornim mai multe pe Azure, o mutăm în baza de date.
_running: set[tuple[int, str]] = set()
_lock = Lock()


def start(document_id: int, summary_type: str) -> bool:
    """Notează că rezumatul a început. Întoarce False dacă se făcea deja."""
    with _lock:
        if (document_id, summary_type) in _running:
            return False
        _running.add((document_id, summary_type))
        return True


def finish(document_id: int, summary_type: str) -> None:
    with _lock:
        _running.discard((document_id, summary_type))


def get_types(document_id: int) -> list[str]:
    with _lock:
        return sorted(kind for doc_id, kind in _running if doc_id == document_id)

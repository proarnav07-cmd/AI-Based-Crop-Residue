"""Tiny local RAG: keyword retrieval from starter knowledge text files."""

from pathlib import Path
import re


KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"


def _words(text):
    return set(re.findall(r"[a-z]+", text.lower()))


def retrieve(query, top_k=2):
    """Return the best local text chunks for a query."""
    query_words = _words(query)
    results = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        words = _words(text)
        score = len(query_words & words)
        if score:
            results.append(
                {
                    "option": path.stem,
                    "source": path.name,
                    "text": text,
                    "score": score,
                }
            )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]

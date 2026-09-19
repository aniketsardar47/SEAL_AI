from __future__ import annotations

import re
from pathlib import Path

from . import config


_WORD_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_'-]*")
_STOP_WORDS = {
    'a', 'an', 'and', 'are', 'as', 'at', 'be', 'by', 'for', 'from', 'how',
    'i', 'in', 'is', 'it', 'me', 'of', 'on', 'or', 'that', 'the', 'this',
    'to', 'was', 'what', 'when', 'where', 'which', 'who', 'with', 'you',
}


def _terms(value: str) -> set[str]:
    return {
        term.lower() for term in _WORD_RE.findall(value or '')
        if len(term) > 1 and term.lower() not in _STOP_WORDS
    }


def _chunks(content: str, chunk_size: int = 1800) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", content) if part.strip()]
    chunks: list[str] = []
    current = ''
    for paragraph in paragraphs:
        if current and len(current) + len(paragraph) + 2 > chunk_size:
            chunks.append(current)
            current = ''
        if len(paragraph) > chunk_size:
            if current:
                chunks.append(current)
                current = ''
            chunks.extend(paragraph[index:index + chunk_size] for index in range(0, len(paragraph), chunk_size))
        else:
            current = f'{current}\n\n{paragraph}'.strip()
    if current:
        chunks.append(current)
    return chunks


def retrieve(query: str, limit: int = 4) -> list[dict]:
    """Retrieve relevant excerpts from the local knowledge directory."""
    query_terms = _terms(query)
    if not query_terms:
        return []

    hits = []
    for path in config.KNOWLEDGE_DIR.rglob('*'):
        if not path.is_file():
            continue
        try:
            content = path.read_bytes().decode('utf-8', errors='replace')
        except OSError:
            continue
        for index, text in enumerate(_chunks(content)):
            text_terms = _terms(text)
            overlap = query_terms & text_terms
            if not overlap:
                continue
            score = len(overlap) / max(len(query_terms), 1)
            if query.lower().strip() in text.lower():
                score += 0.5
            if path.name.lower() in query.lower():
                score += 0.25
            hits.append({
                'doc': str(path.relative_to(config.KNOWLEDGE_DIR)).replace('\\', '/'),
                'score': round(score, 4),
                'text': text[:config.KB_CHUNK_CHARS],
                'chunk': index,
            })

    hits.sort(key=lambda item: item['score'], reverse=True)
    return hits[:max(1, limit)]
import json
import math
import re
import sqlite3
from pathlib import Path

from fastapi import HTTPException

from .config import INDEX_PATH, KNOWLEDGE_DIR
from .ollama import embed_texts


def _chunks_from_markdown(path: Path, text: str, max_chars: int = 1000) -> list[dict[str, str]]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[dict[str, str]] = []
    current: list[str] = []
    current_size = 0
    heading = "Guia"

    def save_chunk() -> None:
        if current:
            chunks.append(
                {
                    "source": path.name,
                    "heading": heading,
                    "text": "\n\n".join(current),
                }
            )

    for paragraph in paragraphs:
        if paragraph.startswith("#"):
            if current:
                save_chunk()
                current = []
                current_size = 0
            heading = paragraph.lstrip("#").strip() or "Guia"
        remaining = paragraph
        while remaining:
            available = max_chars - current_size - (2 if current else 0)
            if available <= 0:
                save_chunk()
                current = []
                current_size = 0
                available = max_chars

            piece = remaining[:available].strip()
            if piece:
                current.append(piece)
                current_size += len(piece) + (2 if len(current) > 1 else 0)
            remaining = remaining[len(piece):].strip()
            if remaining:
                save_chunk()
                overlap = current[-1][-160:] if current else ""
                current = [overlap] if overlap else []
                current_size = len(overlap)

    save_chunk()
    return chunks


def load_knowledge_chunks() -> list[dict[str, str]]:
    chunks: list[dict[str, str]] = []
    for path in sorted(KNOWLEDGE_DIR.rglob("*.md")):
        chunks.extend(_chunks_from_markdown(path, path.read_text(encoding="utf-8")))
    return chunks


async def rebuild_index() -> int:
    chunks = load_knowledge_chunks()
    if not chunks:
        raise RuntimeError(f"Nenhum arquivo Markdown encontrado em {KNOWLEDGE_DIR}.")

    embeddings: list[list[float]] = []
    for offset in range(0, len(chunks), 32):
        batch = chunks[offset:offset + 32]
        embeddings.extend(await embed_texts([chunk["text"] for chunk in batch]))

    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(INDEX_PATH) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY,
                source TEXT NOT NULL,
                heading TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT NOT NULL
            )
            """
        )
        with connection:
            connection.execute("DELETE FROM knowledge_chunks")
            connection.executemany(
                """
                INSERT INTO knowledge_chunks (source, heading, content, embedding)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (
                        chunk["source"],
                        chunk["heading"],
                        chunk["text"],
                        json.dumps(embedding),
                    )
                    for chunk, embedding in zip(chunks, embeddings, strict=True)
                ],
            )
    return len(chunks)


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0
    return sum(a * b for a, b in zip(left, right, strict=True)) / (left_norm * right_norm)


async def retrieve(question: str, limit: int = 4) -> list[dict[str, str]]:
    if not INDEX_PATH.exists():
        raise HTTPException(
            status_code=503,
            detail="A base de conhecimento ainda não foi indexada. Execute `python -m app.index`.",
        )

    query_embedding = (await embed_texts([question]))[0]
    with sqlite3.connect(INDEX_PATH) as connection:
        rows = connection.execute(
            "SELECT source, heading, content, embedding FROM knowledge_chunks"
        ).fetchall()
    if not rows:
        raise HTTPException(status_code=503, detail="A base de conhecimento está vazia.")

    ranked = sorted(
        (
            (
                _cosine_similarity(query_embedding, json.loads(embedding)),
                {"source": source, "heading": heading, "text": content},
            )
            for source, heading, content, embedding in rows
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    return [chunk for score, chunk in ranked[:limit] if score > 0.15]

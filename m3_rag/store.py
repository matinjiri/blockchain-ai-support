"""Persistent cosine retrieval, with explicitly supplied BGE-M3 vectors."""
import json
import unicodedata
from time import perf_counter

import chromadb
from chromadb.config import Settings
from chromadb.errors import NotFoundError

from .corpus import CHUNK_POLICY, digest
from .model import DIGEST, MODEL

BATCH = 16


def index_key(sources, model_digest=DIGEST):
    specification = json.dumps([CHUNK_POLICY, MODEL, model_digest, sources],
                               sort_keys=True, ensure_ascii=False).encode()
    return f"m3-{digest(specification)[:24]}"


def normalize_query(query):
    query = " ".join(unicodedata.normalize("NFC", query).split())
    if not query or len(query) > 1600:
        raise ValueError("Query must be between 1 and 1600 characters")
    return query


def client(path):
    return chromadb.PersistentClient(path=str(path), settings=Settings(anonymized_telemetry=False))


def build(path, name, chunks, embedder):
    db = client(path)
    collection = db.get_or_create_collection(
        name, embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"model": MODEL, "digest": DIGEST, "chunk_policy": CHUNK_POLICY, "complete": False},
    )
    ids = {chunk.id for chunk in chunks}
    if len(ids) != len(chunks) or not ids:
        raise ValueError("The corpus must have unique nonempty chunk IDs")
    existing = set(collection.get(include=[])["ids"])
    if existing - ids:
        raise ValueError("Index contains chunks outside the pinned corpus")
    if collection.metadata.get("complete") and existing != ids:
        raise ValueError("Sealed index is missing chunks")
    missing = [chunk for chunk in chunks if chunk.id not in existing]
    for start in range(0, len(missing), BATCH):
        batch = missing[start:start + BATCH]
        vectors, _ = embedder.embed([chunk.embedding_text for chunk in batch])
        collection.upsert(ids=[chunk.id for chunk in batch], embeddings=vectors,
                          documents=[chunk.text for chunk in batch],
                          metadatas=[chunk.metadata for chunk in batch])
    if set(collection.get(include=[])["ids"]) != ids:
        raise RuntimeError("Index coverage check failed")
    collection.modify(metadata={**collection.metadata, "complete": True, "count": len(ids)})
    return {"collection": name, "chunks": len(chunks), "embedded": len(missing)}


class Retriever:
    def __init__(self, path, name, embedder):
        self.embedder = embedder
        try:
            self.collection = client(path).get_collection(name, embedding_function=None)
        except NotFoundError as error:
            raise RuntimeError("Pinned M3 index is missing. Run fetch and build first.") from error
        meta = self.collection.metadata
        if not meta or not meta.get("complete") or meta.get("digest") != DIGEST:
            raise RuntimeError("Index is incomplete or uses a different embedding model")
        self.count = self.collection.count()
        if self.count <= 0 or self.count != meta.get("count"):
            raise RuntimeError("Index chunk count does not match the sealed corpus")

    def query(self, text, k=5):
        if not 1 <= k <= 50:
            raise ValueError("k must be between 1 and 50")
        start = perf_counter()
        vectors, timing = self.embedder.embed([normalize_query(text)])
        embedded = perf_counter()
        raw = self.collection.query(query_embeddings=vectors, n_results=self.count,
                                    include=["documents", "distances", "metadatas"])
        hits = []
        seen = set()
        for id_, document, distance, metadata in zip(*(raw[key][0] for key in
                                                       ("ids", "documents", "distances", "metadatas")), strict=True):
            section = metadata["section_id"]
            if section not in seen:
                hits.append({"chunk_id": id_, "text": document,
                             "cosine_similarity": 1.0 - distance, **metadata})
                seen.add(section)
                if len(hits) == k:
                    break
        end = perf_counter()
        return hits, {"embedding_ms": (embedded - start) * 1000,
                      "search_ms": (end - embedded) * 1000, "total_ms": (end - start) * 1000,
                      "ollama": timing}

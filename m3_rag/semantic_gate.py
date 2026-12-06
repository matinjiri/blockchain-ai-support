"""Standalone evidence sufficiency over existing Ethereum and Binance collections."""
from contextvars import ContextVar
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from urllib.error import URLError
from urllib.request import Request

import numpy as np
from chromadb.errors import ChromaError

from .binance_corpus import (CITATION_FIELDS as BINANCE_CITATIONS, DB_DIRECTORY, SNAPSHOT, STATE_BOUNDARY,
                            collection_key, public_metadata, reviewed_chunks)
from .corpus import iter_chunks, manifest
from .model import DIGEST, DIMENSIONS, ENDPOINT, Embedder
from .retrieval_deadline import DeadlineRunner, RetrievalBusy, remaining
from .semantic_catalog import INTENTS
from .semantic_concepts import CUES, abstention, concepts
from .store import Retriever, index_key, normalize_query
from .sufficiency import CITATION_FIELDS, canonical, decision

BUDGET_SECONDS = 1.5
PROTOTYPES = "semantic-intent-vectors.json"
SCOPES = tuple(INTENTS)
AMBIGUITY_MARGIN = 0.015
MIN_INTENT_ALIGNMENT = 0.45
_context_deadline = ContextVar("m3_request_deadline", default=None)


def intent_snapshot(catalog=INTENTS):
    return [[scope, intent.name, intent.description] for scope, entries in catalog.items() for intent in entries]


def prototype_digest(catalog=INTENTS):
    return hashlib.sha256(json.dumps(intent_snapshot(catalog), ensure_ascii=False).encode()).hexdigest()


def prepare(root, embedder, *, catalog=INTENTS):
    spec = intent_snapshot(catalog)
    vectors = []
    for start in range(0, len(spec), 16):
        batch, _ = embedder.embed([description for _, _, description in spec[start:start + 16]])
        vectors.extend(batch)
    cache = {"digest": DIGEST, "prototypes": prototype_digest(catalog), "vectors": vectors}
    root.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as file:
        staging = Path(file.name)
        json.dump(cache, file, separators=(",", ":"))
    try:
        staging.replace(root / PROTOTYPES)
    finally:
        staging.unlink(missing_ok=True)
    return len(vectors)


class DeadlineEmbedder(Embedder):
    """Reuse the pinned embedding behavior with a remaining-time HTTP timeout."""
    def get(self, route, payload=None):
        deadline = _context_deadline.get()
        timeout = remaining(deadline) if deadline is not None else 5
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        request = Request(ENDPOINT + route, data, {"Content-Type": "application/json"})
        with self.opener.open(request, timeout=timeout) as response:
            result = json.load(response)
        if deadline is not None:
            remaining(deadline)
        return result

    def embed_until(self, text, deadline):
        token = _context_deadline.set(deadline)
        try:
            return self.embed([normalize_query(text)])[0][0]
        finally:
            _context_deadline.reset(token)


@dataclass
class CorpusReader:
    chunks: dict
    reader: Retriever

    def search(self, vector):
        raw = self.reader.collection.query(query_embeddings=[vector], n_results=self.reader.count,
                                           include=["documents", "metadatas"])
        hits = {}
        for id_, document, metadata in zip(raw["ids"][0], raw["documents"][0], raw["metadatas"][0], strict=True):
            chunk = self.chunks.get(id_)
            if chunk is None or chunk.metadata != metadata or chunk.text != document:
                raise ValueError("Retrieved evidence differs from the pinned corpus")
            hits.setdefault(metadata["section_id"], []).append(chunk)
        return hits


def corpus_readers(root, embedder):
    sources = manifest()
    eth = {chunk.id: chunk for chunk in iter_chunks(root / "sources", sources)}
    snapshot = json.loads(SNAPSHOT.read_bytes())
    exchange = {chunk.id: chunk for chunk in reviewed_chunks(snapshot)}
    return {
        "ethereum": CorpusReader(eth, Retriever(root / "chroma", index_key(sources), embedder)),
        "binance": CorpusReader(exchange, Retriever(root / DB_DIRECTORY, collection_key(snapshot), embedder)),
    }


def match_witnesses(chunks, witnesses):
    return {chunk.id for chunk in chunks.values() for section, fragments in witnesses
            if chunk.metadata["section_id"] == section
            and all(fragment in canonical(chunk.text) for fragment in fragments)}


def read_prototypes(root, *, catalog=INTENTS):
    cache = json.loads((root / PROTOTYPES).read_bytes())
    if cache["digest"] != DIGEST or cache["prototypes"] != prototype_digest(catalog):
        raise ValueError("Intent vector cache differs from the pinned model or catalog. Run prepare.")
    signatures = intent_snapshot(catalog)
    matrix = np.asarray(cache["vectors"], dtype=np.float64)
    if (matrix.shape != (len(signatures), DIMENSIONS) or not np.isfinite(matrix).all()
            or np.any(np.abs(np.sum(matrix * matrix, axis=1) - 1.0) > 0.005)):
        raise ValueError("Invalid cached intent vectors")
    return {(scope, name): vector for (scope, name, _), vector in zip(signatures, matrix, strict=True)}


def present(scope, status, reason, intent=None, citations=()):
    evidence_class = None
    if status == "SUPPORTED":
        evidence_class = "public_protocol_documentation" if scope == "ethereum" else citations[0]["evidence_scope"]
    return {**decision(status, reason, intent, citations), "scope": scope,
            "evidence_class": evidence_class, "verified_state": STATE_BOUNDARY.copy()}


class SemanticGate:
    catalog = INTENTS
    intent_readers = None

    def __init__(self, corpora, prototypes, embedder, runner=None, *, catalog=INTENTS, intent_readers=None):
        self.corpora = corpora
        self.prototypes = prototypes
        self.embedder = embedder
        self.catalog = catalog
        self.intent_readers = intent_readers or {}
        self.runner = runner if runner is not None else DeadlineRunner()
        self.witnesses = {}
        for scope, entries in self.catalog.items():
            for intent in entries:
                if set(intent.concepts) - CUES.keys():
                    raise ValueError(f"Unknown concept in {intent.name}")
                requirements = [intent.witnesses]
                if intent.secondary:
                    requirements.append(intent.secondary)
                reader = self.reader_for(scope, intent.name)
                allowed = [match_witnesses(reader.chunks, group) for group in requirements]
                if not all(allowed):
                    raise ValueError(f"No pinned witness for {scope}/{intent.name}")
                self.witnesses[scope, intent.name] = allowed

    def reader_for(self, scope, name):
        return (self.intent_readers or {}).get((scope, name), self.corpora[scope])

    def _lookup(self, query, scope, candidates, deadline):
        vector = self.embedder.embed_until(query, deadline)
        embedding_done = perf_counter()
        arr = np.asarray(vector, dtype=np.float64)
        ranked_intents = sorted(((float(self.prototypes[scope, intent.name] @ arr), intent)
                                 for intent in candidates), key=lambda row: (-row[0], row[1].name))
        if ranked_intents[0][0] < MIN_INTENT_ALIGNMENT:
            return present(scope, "UNCERTAIN", "weak_semantic_intent_alignment"), None
        if (len(ranked_intents) > 1
                and ranked_intents[0][0] - ranked_intents[1][0] < AMBIGUITY_MARGIN):
            return present(scope, "UNCERTAIN", "ambiguous_semantic_intent"), None
        intent = ranked_intents[0][1]
        grouped = self.reader_for(scope, intent.name).search(vector)
        remaining(deadline)
        top = [chunk for section in list(grouped.values())[:5] for chunk in section]
        citations = []
        fields = CITATION_FIELDS if scope == "ethereum" else BINANCE_CITATIONS
        for eligible in self.witnesses[scope, intent.name]:
            witness = next((chunk for chunk in top if chunk.id in eligible), None)
            if witness is None:
                result = present(scope, "UNCERTAIN", "no_verified_passage_in_top_5", intent.name)
                break
            citation = {key: witness.metadata[key] for key in fields}
            citation["chunk_id"] = witness.id
            citations.append(citation if scope == "ethereum" else public_metadata(citation))
        else:
            result = present(scope, "SUPPORTED", "pinned_passage_matches_intent", intent.name, citations)
        return result, {"ranked_sections": list(grouped)[:10],
                        "embedding_ms": (embedding_done - (deadline - BUDGET_SECONDS)) * 1000}

    def assess(self, query, scope):
        start = perf_counter()
        deadline = start + BUDGET_SECONDS
        trace = None
        attempted = False
        if not isinstance(scope, str) or scope not in self.corpora:
            result = present(None, "UNCERTAIN", "unknown_corpus_scope")
        elif early := abstention(query, scope):
            result = present(scope, *early)
        else:
            features = concepts(canonical(query))
            candidates = [intent for intent in self.catalog[scope] if set(intent.concepts) <= features]
            if not candidates:
                result = present(scope, "UNCERTAIN", "no_compatible_documentation_intent")
            else:
                attempted = True
                try:
                    result, trace = self.runner.call(
                        lambda end: self._lookup(query, scope, candidates, end), deadline)
                except RetrievalBusy:
                    result = present(scope, "UNCERTAIN", "retrieval_busy")
                except TimeoutError:
                    result = present(scope, "UNCERTAIN", "retrieval_deadline_exceeded")
                except URLError as error:
                    reason = ("retrieval_deadline_exceeded" if isinstance(error.reason, TimeoutError)
                              else "retrieval_unavailable")
                    result = present(scope, "UNCERTAIN", reason)
                except (ChromaError, RuntimeError, OSError, ValueError):
                    result = present(scope, "UNCERTAIN", "retrieval_unavailable")
        return result, trace, {"gate_ms": (perf_counter() - start) * 1000, "retrieval_attempted": attempted}

"""Bounded access to the existing pinned Qwen model and sealed retrieval indexes."""
from hashlib import sha256
import json
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

from m34_integration.__main__ import QWEN_DIGEST
from m3_rag.binance_corpus import CORPUS, public_metadata
from m3_rag.corpus import NoRedirect, iter_chunks, manifest
from m3_rag.model import ENDPOINT, MODEL as BGE
from m3_rag.semantic_gate import CorpusReader, DeadlineEmbedder, corpus_readers
from m3_rag.store import Retriever, index_key
from m4.instrument import UsageOpener, model_call
from m4.telemetry import span
from .contracts import native_plan, native_tools

QWEN = "qwen2.5:3b"


def remaining(deadline, maximum=15):
    left = deadline - perf_counter()
    if left <= 0:
        raise TimeoutError("Agent request budget exhausted")
    return min(left, maximum)


class Qwen:
    trace_prefix = "m61"
    def __init__(self):
        self.opener = UsageOpener(build_opener(ProxyHandler({}), NoRedirect()))
        self.checked = False

    def request(self, path, payload, deadline):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        request = Request(ENDPOINT + path, data, {"Content-Type": "application/json"})
        with self.opener.open(request, timeout=remaining(deadline)) as response:
            content = json.load(response)
        remaining(deadline)
        return content

    def ask(self, stage, system, data, schema, deadline):
        if not self.checked:
            tags = self.request("/api/tags", None, deadline)
            if not any(row.get("name") == QWEN and row.get("digest") == QWEN_DIGEST for row in tags["models"]):
                raise ValueError("Pinned Qwen model is unavailable")
            self.checked = True
        with model_call(self.trace_prefix + "." + stage, "generation", QWEN) as generation:
            generation["model_id"] = QWEN
            body = {
                "model": QWEN, "stream": False,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)}],
                "options": {"temperature": 0, "seed": 61, "num_ctx": 4096, "num_predict": 330},
                "keep_alive": "5m",
            }
            if stage == "plan":
                body["tools"] = native_tools()
            else:
                body["format"] = schema.model_json_schema()
            response = self.request("/api/chat", body, deadline)
            if response.get("done") is not True or response.get("done_reason") == "length":
                raise ValueError("Incomplete structured model response")
            message = response["message"]
            return native_plan(message) if stage == "plan" else schema.model_validate_json(message["content"])


class Documents:
    def __init__(self, root):
        self.root = root
        self.readers = None
        self.embedder = None

    def _initialize(self):
        from m5.knowledge import KNOWLEDGE, supplemental_sources

        self.embedder = DeadlineEmbedder()
        self.embedder.opener = UsageOpener(self.embedder.opener)
        self.readers = corpus_readers(self.root, self.embedder)
        if (KNOWLEDGE / "chroma" / "chroma.sqlite3").is_file():
            extra = supplemental_sources()
            eth = self.readers["ethereum"]
            chunks = {**eth.chunks, **{c.id: c for c in iter_chunks(KNOWLEDGE / "sources", extra)}}
            reader = Retriever(KNOWLEDGE / "chroma", index_key(manifest() + extra), self.embedder)
            self.readers["ethereum"] = CorpusReader(chunks, reader)

    def search(self, query, deadline, *, k=4, rank=None, per_section=1, prefix="m61", scope=None,
               include_scores=False):
        with span(prefix + ".retrieval", "retriever") as observed:
            observed.update(query_digest=sha256(query.encode()).hexdigest()[:16], query_chars=len(query))
            if self.readers is None:
                self._initialize()
            with model_call(prefix + ".embeddings", "embedding", BGE) as embedding:
                embedding["model_id"] = BGE
                vector = self.embedder.embed_until(query, deadline)
            rows = []
            seen = set()
            for name, reader in self.readers.items():
                if scope is not None and name != scope:
                    continue
                remaining(deadline)
                raw = reader.reader.collection.query(query_embeddings=[vector], n_results=reader.reader.count,
                                                    include=["documents", "metadatas", "distances"])
                for identifier, text, meta, distance in zip(
                    *(raw[key][0] for key in ("ids", "documents", "metadatas", "distances")), strict=True
                ):
                    chunk = reader.chunks.get(identifier)
                    if chunk is None or chunk.text != text or chunk.metadata != meta:
                        raise ValueError("Retrieved evidence differs from its sealed corpus")
                    section = meta["section_id"]
                    if rank is not None or section not in seen:
                        metadata = public_metadata(meta) if meta.get("corpus") == CORPUS else meta
                        rows.append((distance, section, {"chunk_id": identifier, "text": text, **metadata}))
                        seen.add(section)
            rows.sort(key=rank(query, rows) if rank else lambda row: (row[0], row[1]))
            results = []
            sections = {}
            for distance, section, row in rows:
                if sections.get(section, 0) < per_section:
                    results.append({**row, "cosine_similarity": 1.0 - distance} if include_scores else row)
                    sections[section] = sections.get(section, 0) + 1
                    if len(results) == k:
                        break
            observed["sections"] = [row["section_id"] for row in results]
            return results

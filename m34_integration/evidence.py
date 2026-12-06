"""Revalidate a semantic gate result at the application boundary."""
from dataclasses import dataclass
from time import perf_counter

from m3_rag.binance_corpus import CITATION_FIELDS as BINANCE_FIELDS, STATE_BOUNDARY, public_metadata
from m3_rag.retrieval_deadline import DeadlineRunner, RetrievalBusy
from m3_rag.semantic_catalog import INTENTS
from m3_rag.semantic_concepts import abstention, concepts
from m3_rag.semantic_gate import BUDGET_SECONDS, match_witnesses
from m3_rag.sufficiency import CITATION_FIELDS, canonical

from .guidance import GUIDANCE


@dataclass(frozen=True)
class Evidence:
    scope: str
    status: str
    reason: str
    intent: str | None = None
    evidence_class: str | None = None
    citations: tuple = ()
    passages: tuple = ()
    ranked_sections: tuple = ()

    def trace(self):
        return {"scope": self.scope, "status": self.status, "reason": self.reason, "intent": self.intent,
                "evidence_class": self.evidence_class, "ranked_sections": list(self.ranked_sections),
                "citations": list(self.citations), "gate_state": STATE_BOUNDARY.copy()}


class EvidenceBoundary:
    def __init__(self, gate, corpora, *, catalog=INTENTS, guidance=GUIDANCE):
        self.gate = gate
        self.runner = DeadlineRunner()
        self.catalog = {scope: {i.name: i for i in intents} for scope, intents in catalog.items()}
        self.guidance = guidance
        self.citations = {}
        self.sections = {}
        self.witnesses = {}
        for scope, chunks in corpora.items():
            fields = CITATION_FIELDS if scope == "ethereum" else BINANCE_FIELDS
            self.citations[scope] = {}
            for chunk in chunks.values():
                citation = {**{field: chunk.metadata[field] for field in fields}, "chunk_id": chunk.id}
                if scope == "binance":
                    citation = public_metadata(citation)
                self.citations[scope][chunk.id] = (citation, chunk.text)
            self.sections[scope] = {c.metadata["section_id"] for c in chunks.values()}
            for intent in catalog[scope]:
                self.witnesses[scope, intent.name] = tuple(
                    match_witnesses(chunks, group) for group in (intent.witnesses, intent.secondary) if group
                )

    def verify(self, question, scope):
        invalid = Evidence(scope, "UNCERTAIN", "invalid_evidence")
        raw, trace, _ = self.gate.assess(question, scope)
        if not isinstance(raw, dict) or raw.get("scope") != scope:
            return invalid
        status, citations = raw.get("status"), raw.get("citations")
        if not isinstance(citations, list) or not isinstance(raw.get("reason"), str):
            return invalid
        ranked = trace.get("ranked_sections") if isinstance(trace, dict) else None
        if (not isinstance(ranked, list) or len(ranked) > 10
                or any(not isinstance(s, str) or s not in self.sections[scope] for s in ranked)
                or len(set(ranked)) != len(ranked)):
            ranked = []
        if status in ("UNCERTAIN", "OUT_OF_SCOPE"):
            return invalid if citations else Evidence(scope, status, raw["reason"], ranked_sections=tuple(ranked))
        name = raw.get("intent")
        if (status != "SUPPORTED" or raw["reason"] != "pinned_passage_matches_intent"
                or not isinstance(name, str) or name not in self.guidance[scope] or name not in self.catalog[scope]
                or raw.get("verified_state") != STATE_BOUNDARY or abstention(question, scope)):
            return invalid
        intent = self.catalog[scope][name]
        if not set(intent.concepts) <= concepts(canonical(question)):
            return invalid
        groups = self.witnesses[scope, name]
        if len(citations) != len(groups):
            return invalid
        confirmed, passages = [], []
        for supplied, eligible in zip(citations, groups, strict=True):
            id_ = supplied.get("chunk_id") if isinstance(supplied, dict) else None
            if not isinstance(id_, str) or id_ not in eligible:
                return invalid
            pinned, passage = self.citations[scope][id_]
            if supplied != pinned or pinned["section_id"] not in ranked[:5]:
                return invalid
            confirmed.append(pinned.copy())
            passages.append(passage)
        evidence_class = ("public_protocol_documentation" if scope == "ethereum"
                          else confirmed[0]["evidence_scope"])
        if raw.get("evidence_class") != evidence_class:
            return invalid
        return Evidence(scope, "SUPPORTED", raw["reason"], name, evidence_class,
                        tuple(confirmed), tuple(passages), tuple(ranked))

    def assess(self, question, scope):
        deadline = perf_counter() + BUDGET_SECONDS
        try:
            return self.runner.call(lambda _: self.verify(question, scope), deadline)
        except RetrievalBusy:
            return Evidence(scope, "UNCERTAIN", "retrieval_busy")
        except TimeoutError:
            return Evidence(scope, "UNCERTAIN", "retrieval_deadline_exceeded")
        except (RuntimeError, ValueError, KeyError, TypeError, OSError):
            return Evidence(scope, "UNCERTAIN", "retrieval_unavailable")

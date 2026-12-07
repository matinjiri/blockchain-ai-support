"""M7's native tool loop with scoped, checked documentation evidence."""

import re

from m4.telemetry import span
from m7.agent import FOOTNOTE, INLINE_LINK, RAW_ID, Agent as NativeAgent, publication_issue, publish
from m7.model import GEMMA, SYSTEM, Model
from m7.privacy import URL, retained
from m7.tools import DOCS, SOURCE_MARKER
from m3_rag.binance_corpus import CORPUS

from .corpus import ROOT, ExpandedDocuments
from .relevance import TOP_K, evidence_input, relevant, validate

ENVIRONMENT = "m71-local-experimental"
TRACE = "m71.request"
EMPTY_MARKERS = re.compile(r"\[[\[\],; \t]*\]")
EVIDENCE_INSTRUCTIONS = (
    "For a public documentation request, invoke the appropriate documentation search directly. "
    "Search for the actual subject and use earlier user turns only to resolve "
    "references. A source must answer the requested detail. If no excerpt answers the question, say what is "
    "missing. Explain the supported part in the user's language, then cite only the IDs that support the prose, "
    "for example [[S1]]. Cite Binance sources for Binance policy. Preserve the product, conditions and units. "
    "Distinguish current account data from public guidance. Keep answers concise and omit unsupported figures. "
    "Never invent a source or write links."
)


class Gemma(Model):
    trace_prefix = "m71"

    def __init__(self):
        super().__init__(GEMMA)


def context(turn):
    users = [row["content"] for row in turn.messages if row["role"] == "user"]
    return {"question": users[-1], "earlier_user_turns": [text[:350] for text in users[-3:-1]]}


def documentation_prose(draft, *, verified_chain=False):
    if verified_chain:
        # The shared publisher renders independently verified observations from the worker.
        draft = "\n".join(line for line in draft.splitlines() if not RAW_ID.search(line))
    text = INLINE_LINK.sub(r"\1", draft)
    text = EMPTY_MARKERS.sub("", SOURCE_MARKER.sub("", FOOTNOTE.sub("", text)))
    text = re.sub(r"(?:^|\n)\s*(?:sources?|citations?|منابع)\s*:\s*$", "", text, flags=re.I)
    return URL.sub("", text).strip()


class Agent(NativeAgent):
    trace_prefix = "m71"
    environment = ENVIRONMENT
    system = re.sub(r"For documentation,[^\n]+", EVIDENCE_INSTRUCTIONS, SYSTEM)
    release_feedback = ("Your draft did not establish a source. For questions about public documentation or rules, "
                        "invoke the appropriate documentation search tool now without asking for permission. "
                        "A general public rule does not require access to an account. For private information, "
                        "state the access limit. For verified chain data, use only supplied identifiers.")

    def __init__(self, model=None, docs=None, **kwargs):
        super().__init__(model if model is not None else Gemma(),
                         docs if docs is not None else ExpandedDocuments(ROOT), **kwargs)

    def retrieve(self, turn, name, query, deadline):
        scope = DOCS[name]
        with span("m71.candidates", "retriever") as trace:
            if self.debug:
                trace["input"] = retained(query)
            candidates = self.docs.search(query, deadline, scope=scope, k=TOP_K, prefix="m71", include_scores=True)
            if any((row.get("corpus") == CORPUS) != (scope == "binance") for row in candidates):
                raise ValueError("source_scope_mismatch")
            selected = relevant(self.model, context(turn), candidates, deadline, debug=self.debug)
            existing = {row["chunk_id"]: key for key, row in turn.documents.items()}
            sources = {}
            hits = []
            for row in selected:
                key = existing.get(row["chunk_id"])
                if key is None:
                    key = f"S{len(turn.documents) + len(sources) + 1}"
                    sources[key] = {**row, "scope": scope}
                hits.append({"id": key, **evidence_input(row)})
            trace["selected"] = [row["section_id"] for row in selected]
            return sources, hits

    def finish(self, turn, draft, deadline):
        result = self.checked_reply(turn, draft, deadline)
        return {**result, "agent": "m71"}

    def can_repair_release(self, turn):
        return not turn.calls and not turn.requested_sources

    def checked_reply(self, turn, draft, deadline):
        if not turn.requested_sources:
            return publish(turn, draft)
        keys = list(dict.fromkeys(key.upper() for key in SOURCE_MARKER.findall(draft)))
        verified_chain = any(row["data"]["verification_status"] == "VERIFIED" for row in turn.observations)
        prose = documentation_prose(draft, verified_chain=verified_chain)
        if not turn.documents:
            reason = "no_relevant_evidence"
        elif not prose or len(keys) > 3 or any(key not in turn.documents for key in keys):
            reason = "relevant_citation_missing_or_invalid"
        else:
            proposed = keys or list(turn.documents)[:TOP_K]
            candidates = {key: turn.documents[key] for key in proposed}
            reason, verified = validate(self.model, context(turn), prose, candidates, deadline)
            if verified:
                released = prose + "\n" + " ".join(f"[[{key}]]" for key in verified)
                issue = publication_issue(turn, released)
                if issue is None:
                    result = publish(turn, released, checked_evidence=True, partial_evidence=reason == "partial")
                    dates = sorted({candidates[key]["retrieved_on"] for key in verified if candidates[key].get("review_by")})
                    if dates:
                        label = "تاریخ بررسی جدول کارمزد" if turn.locale == "fa" else "Fee schedule checked on"
                        result["answer"] += "\n\n" + label + " " + ", ".join(dates) + "."
                    return result
                reason = issue
        turn.errors.append(reason)
        return publish(turn, "", checked_evidence=True)

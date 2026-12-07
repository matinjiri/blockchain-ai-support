"""Build a separate, versioned Binance collection for M7.1."""

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from m3_rag.binance_corpus import CORPUS, SNAPSHOT, reviewed_chunks, stable_bytes
from m3_rag.corpus import Chunk, digest
from m3_rag.model import Embedder
from m3_rag.semantic_gate import CorpusReader
from m3_rag.store import Retriever, build, index_key
from m34_integration.m2_bridge import PROJECT
from m61.backends import Documents

SUPPLEMENT = Path(__file__).with_name("binance_sources.json")
ROOT = PROJECT / ".m3"
DB_DIRECTORY = "binance-m71-chroma"


def evidence():
    base = json.loads(SNAPSHOT.read_bytes())
    extra = json.loads(SUPPLEMENT.read_bytes())
    chunks = reviewed_chunks(base)
    sections = {chunk.metadata["section_id"] for chunk in chunks}
    for source in extra["sources"]:
        url = urlsplit(source["url"])
        if (url.scheme != "https" or url.netloc != "www.binance.com" or url.query or url.fragment
                or not url.path.startswith(("/en/fee/", "/en/support/faq/"))):
            raise ValueError("Expected an official English Binance source URL")
        retrieved = date.fromisoformat(source["retrieved_on"])
        until = date.fromisoformat(source["review_by"]) if source.get("review_by") else None
        if until and until <= retrieved:
            raise ValueError("Fee snapshot review date must follow retrieval")
        for note in source["notes"]:
            section = "binance/" + note["id"]
            if (section in sections or not re.fullmatch(r"[a-z0-9-]+", note["id"])
                    or not 1 <= len(note["text"].split()) <= 160):
                raise ValueError(f"Invalid or duplicate Binance note: {section}")
            sections.add(section)
            metadata = {
                "corpus": CORPUS, "publisher": "Binance", "language": "en", "locale": "en",
                "title": source["title"], "section_id": section, "section_title": note["title"],
                "source_url": source["url"], "retrieved_on": retrieved.isoformat(),
                "review_by": until.isoformat() if until else "", "updated_on": source.get("updated_on") or "",
                "regional_applicability": source["applicability"], "category": note["category"],
                "evidence_scope": "public_exchange_guidance",
            }
            chunks.append(Chunk(digest(stable_bytes([metadata, note["text"]]))[:32], note["text"], metadata))
    return index_key({"policy": "m71-binance-v1", "base": base, "supplement": extra}), chunks


class ExpandedDocuments(Documents):
    def _initialize(self):
        super()._initialize()
        name, chunks = evidence()
        reader = Retriever(self.root / DB_DIRECTORY, name, self.embedder)
        self.readers["binance"] = CorpusReader({chunk.id: chunk for chunk in chunks}, reader)


if __name__ == "__main__":
    name, chunks = evidence()
    print(json.dumps(build(ROOT / DB_DIRECTORY, name, chunks, Embedder())))

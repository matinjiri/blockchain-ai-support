"""Load only reviewed local Binance Support notes. No exchange fetch or account access."""
from datetime import date
import json
from pathlib import Path
import re

from .corpus import Chunk, digest
from .store import index_key

SNAPSHOT = Path(__file__).with_name("binance_support.json")
CORPUS = "binance_support"
ARTICLE_PREFIX = "https://www.binance.com/en/support/faq/detail/"
DB_DIRECTORY = "binance-chroma"
CATEGORIES = frozenset({
    "deposit", "withdrawal", "transaction_delay", "failed_transfer", "missing_deposit",
    "incorrect_network", "incorrect_address", "memo_tag", "asset_recovery", "account_verification",
    "withdrawal_restrictions",
})
SCOPE = frozenset({"public_exchange_guidance", "public_chain_verification_guidance"})
STATE_BOUNDARY = {"on_chain_transaction": "NOT_VERIFIED", "exchange_internal_state": "UNAVAILABLE"}
CITATION_FIELDS = ("section_id", "section_title", "source_url", "article_id", "published_on",
                   "updated_on", "locale", "regional_applicability", "category", "reviewed_on", "evidence_scope")


def stable_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def reviewed_chunks(snapshot):
    if snapshot["publisher"] != "Binance Support":
        raise ValueError("Expected reviewed Binance Support sources")
    reviewed = date.fromisoformat(snapshot["reviewed_on"])
    seen = set()
    articles = set()
    chunks = []
    for article in snapshot["sources"]:
        article_id = article["article_id"]
        if (not re.fullmatch(r"(?:[0-9]{12}|[a-f0-9]{32})", article_id)
                or article_id in articles or article["url"] != ARTICLE_PREFIX + article_id
                or article["locale"] != "en" or not article["regional_applicability"].strip()):
            raise ValueError(f"Invalid official Binance article reference: {article_id}")
        articles.add(article_id)
        published = date.fromisoformat(article["published_on"])
        updated = date.fromisoformat(article["updated_on"]) if article["updated_on"] is not None else None
        if not published <= (updated or published) <= reviewed:
            raise ValueError(f"Invalid Binance article dates: {article_id}")
        for note in article["notes"]:
            section = "binance/" + note["id"]
            body = note["text"]
            if (section in seen or not re.fullmatch(r"[a-z0-9-]+", note["id"])
                    or note["category"] not in CATEGORIES or note["evidence_scope"] not in SCOPE
                    or not 1 <= len(body.split()) <= 160):
                raise ValueError(f"Invalid reviewed Binance note: {section}")
            seen.add(section)
            metadata = {
                "corpus": CORPUS, "publisher": snapshot["publisher"], "article_id": article_id,
                "source_url": article["url"], "published_on": article["published_on"],
                "updated_on": article["updated_on"] or "",
                "locale": article["locale"], "regional_applicability": article["regional_applicability"],
                "reviewed_on": snapshot["reviewed_on"], "title": f"Binance Support: {article['title']}",
                "section_title": note["title"], "section_id": section, "category": note["category"],
                "evidence_scope": note["evidence_scope"], "language": "en",
            }
            chunks.append(Chunk(digest(stable_bytes([metadata, body]))[:32], body, metadata))
    if not chunks:
        raise ValueError("No reviewed support notes")
    return chunks


def collection_key(snapshot):
    return index_key({"corpus": CORPUS, "policy": "reviewed-notes-v1", "snapshot": snapshot})


def public_metadata(hit):
    """Chroma metadata uses a string sentinel for an update date the source did not display."""
    return {**hit, "updated_on": hit["updated_on"] or None}

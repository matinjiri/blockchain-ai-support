"""Prepare two product support topics using a separately sealed Ethereum index."""
import json
from pathlib import Path

from chromadb.errors import ChromaError

from m34_integration.evidence import EvidenceBoundary
from m34_integration.guidance import GUIDANCE
from m3_rag.corpus import fetch_all, iter_chunks, manifest
from m3_rag.model import Embedder
from m3_rag.semantic_catalog import INTENTS, Intent
from m3_rag.semantic_gate import CorpusReader, SemanticGate, corpus_readers, prepare, read_prototypes
from m3_rag.store import Retriever, build, index_key

from .config import PROJECT, RUNTIME

KNOWLEDGE = RUNTIME / "ethereum-knowledge"
EXTRA_SOURCES = Path(__file__).with_name("ethereum_sources.json")
INTENT_CATALOG = {**INTENTS, "ethereum": (*INTENTS["ethereum"],
    Intent("erc721_definition", "Define the ERC-721 Ethereum non-fungible token standard, individual NFT ownership and transfers.",
           ("erc721", "explain_standard"),
           (("erc-721/abstract", ("non-fungible tokens", "track and transfer nfts", "ownership of each one")),)),
    Intent("native_eth_transfer", "How to send native Ether ETH from an Ethereum wallet to another wallet, including recipient address, network and fee.",
           ("native_eth", "transfer_action", "how_to"),
           (("ethereum-wallet-guide/send", ("same network as the recipient", "transaction fee", "you can then confirm")),),
           (("ethereum-transactions/fields", ("receiving address", "amount of eth to transfer")),)),
)}
PRODUCT_GUIDANCE = {**GUIDANCE, "ethereum": {**GUIDANCE["ethereum"],
    "erc721_definition": (
        "ERC-721 is an Ethereum standard for non-fungible tokens (NFTs). It defines how compatible smart contracts track ownership and transfer each distinct token.",
        "ERC-721 استاندارد اتریوم برای توکن‌های غیرمثلی (NFT) است. این استاندارد مشخص می‌کند قراردادهای هوشمند سازگار چگونه مالکیت هر توکن منحصربه‌فرد را ثبت و آن را منتقل می‌کنند."),
    "native_eth_transfer": (
        "Open your Ethereum wallet and choose Send. Check the recipient address and confirm that both wallets use the same network. Enter the amount, review the fee, and confirm in your wallet if the details match. This chat cannot send or sign a transaction.",
        "در کیف پول اتریوم گزینهٔ ارسال را انتخاب کنید. آدرس گیرنده را بررسی کنید و مطمئن شوید هر دو کیف پول روی یک شبکه هستند. مبلغ را وارد کنید، کارمزد را بررسی کنید و اگر جزئیات درست است، در کیف پول تأیید کنید. این گفت‌وگو نمی‌تواند تراکنش را ارسال یا امضا کند."),
}}


def supplemental_sources():
    return json.loads(EXTRA_SOURCES.read_bytes())


def evidence(root, embedder):
    readers = corpus_readers(root, embedder)
    try:
        extra = supplemental_sources()
        chunks = {**readers["ethereum"].chunks,
                  **{chunk.id: chunk for chunk in iter_chunks(KNOWLEDGE / "sources", extra)}}
        reader = Retriever(KNOWLEDGE / "chroma", index_key(manifest() + extra), embedder)
        expanded = CorpusReader(chunks, reader)
        original_prototypes = read_prototypes(root)
        prototypes = {**read_prototypes(KNOWLEDGE, catalog=INTENT_CATALOG), **original_prototypes}
        supplemental = {key: expanded for key in prototypes.keys() - original_prototypes.keys()}
        gate = SemanticGate(readers, prototypes, embedder, catalog=INTENT_CATALOG, intent_readers=supplemental)
        return EvidenceBoundary(gate, {"ethereum": chunks, "binance": readers["binance"].chunks},
                                catalog=INTENT_CATALOG, guidance=PRODUCT_GUIDANCE)
    except (OSError, ValueError, RuntimeError, KeyError, ChromaError):
        gate = SemanticGate(readers, read_prototypes(root), embedder)
        return EvidenceBoundary(gate, {scope: corpus.chunks for scope, corpus in readers.items()})


def main():
    root = PROJECT / ".m3"
    base = manifest()
    extra = supplemental_sources()
    source_dir = KNOWLEDGE / "sources"
    fetch_all(source_dir, extra)
    chunks = [*iter_chunks(root / "sources", base), *iter_chunks(source_dir, extra)]
    embedder = Embedder()
    result = build(KNOWLEDGE / "chroma", index_key(base + extra), chunks, embedder)
    try:
        vectors = len(read_prototypes(KNOWLEDGE, catalog=INTENT_CATALOG))
    except (OSError, ValueError, KeyError):
        vectors = prepare(KNOWLEDGE, embedder, catalog=INTENT_CATALOG)
    print(json.dumps({**result, "intent_vectors": vectors}))


if __name__ == "__main__":
    main()

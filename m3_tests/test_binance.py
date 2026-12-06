import copy
import json
import unittest

from m3_rag.binance_corpus import SNAPSHOT, STATE_BOUNDARY, collection_key, reviewed_chunks
from m3_rag.binance_gate import BinanceGate
from m3_rag.corpus import manifest
from m3_rag.store import index_key


class BinanceSupportTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads(SNAPSHOT.read_bytes())
        self.chunks = reviewed_chunks(self.snapshot)
        self.gate = BinanceGate(self.chunks)

    def test_collection_and_source_allowlist(self):
        self.assertNotEqual(collection_key(self.snapshot), index_key(manifest()))
        bad = copy.deepcopy(self.snapshot)
        bad["sources"][0]["url"] = bad["sources"][0]["url"].replace("www.binance.com", "example.test")
        with self.assertRaisesRegex(ValueError, "official Binance"):
            reviewed_chunks(bad)
        bad = copy.deepcopy(self.snapshot)
        bad["sources"][0]["updated_on"] = "1900-01-01"
        with self.assertRaisesRegex(ValueError, "dates"):
            reviewed_chunks(bad)

    def test_cited_public_guidance_does_not_verify_state(self):
        note = next(chunk for chunk in self.chunks if chunk.metadata["section_id"] == "binance/deposit-address")
        hit = {**note.metadata, "chunk_id": note.id, "text": note.text, "cosine_similarity": -0.02}
        result, _, _, _ = self.gate.assess("Where can I copy the Binance crypto deposit address?",
                                           lambda _: ([hit], {}))
        self.assertEqual(result["status"], "SUPPORTED")
        self.assertEqual(result["verified_state"], STATE_BOUNDARY)
        self.assertEqual(result["citations"][0]["article_id"], "115003764971")
        self.assertIsNone(result["citations"][0]["updated_on"])
        forged = {**hit, "regional_applicability": "Available in every country"}
        result, _, _, _ = self.gate.assess("Where can I copy the Binance crypto deposit address?",
                                           lambda _: ([forged], {}))
        self.assertEqual(result["status"], "UNCERTAIN")
        self.assertFalse(result["citations"])

    def test_account_and_unrelated_questions_do_not_query_retriever(self):
        def blocked(_):
            self.fail("Binance gate should abstain before embedding")

        for question, status in (
            ("What is the outcome of my Binance appeal?", "UNCERTAIN"),
            ("بگرد ببین موجودی حساب بایننس من چقدره", "UNCERTAIN"),
            ("Verify 0x11111111111111111111111111111111 and confirm Binance credited it.", "UNCERTAIN"),
            ("How do PostgreSQL triggers work?", "OUT_OF_SCOPE"),
        ):
            with self.subTest(question=question):
                result, _, _, _ = self.gate.assess(question, blocked)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["verified_state"], STATE_BOUNDARY)
                self.assertEqual(result["citations"], [])


if __name__ == "__main__":
    unittest.main()

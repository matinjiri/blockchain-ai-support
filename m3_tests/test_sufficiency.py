import unittest

from m3_rag.corpus import Chunk
from m3_rag.sufficiency import K, RULES, SafetyGate

STATUS_QUERY = "What does receipt status zero mean?"


class SufficiencyTests(unittest.TestCase):
    def setUp(self):
        chunks = []
        for rule in RULES:
            section, words = rule.witnesses[0]
            meta = {"section_id": section, "section_title": section, "version": "fixture",
                    "source_url": "https://example.test/",
                    "permalink": "https://example.test/guide#L1-L5", "line_start": 1, "line_end": 5}
            chunks.append(Chunk(rule.intent, " ".join(words), meta))
        self.gate = SafetyGate(chunks)
        self.receipt = self.hit(chunks[0], similarity=-0.5)
        self.unrelated = self.hit(chunks[1], similarity=0.9999)

    def hit(self, chunk, similarity):
        return {"chunk_id": chunk.id, "text": chunk.text, "cosine_similarity": similarity, **chunk.metadata}

    def assess(self, query, hits):
        return self.gate.assess(query, lambda _: (hits, {}))[0]

    def test_ranked_witness_not_cosine_determines_sufficiency(self):
        result = self.assess(STATUS_QUERY, [self.unrelated, self.receipt])
        self.assertEqual(result["status"], "SUPPORTED")
        self.assertEqual(result["citations"][0]["section_id"], "eip-658/receipt-status")
        self.assertNotIn("cosine_similarity", result["citations"][0])
        self.assertEqual(self.assess(STATUS_QUERY, [self.unrelated] * K + [self.receipt])["status"], "UNCERTAIN")

    def test_swapped_provenance_and_rewritten_text_are_rejected(self):
        for hit in ({**self.receipt, "permalink": "https://elsewhere.test/"},
                    {**self.receipt, "text": "Status means all transactions succeeded."}):
            with self.subTest(hit=hit):
                result = self.assess(STATUS_QUERY, [hit])
                self.assertEqual(result["status"], "UNCERTAIN")
                self.assertEqual(result["citations"], [])

    def test_no_lookup_for_mixed_compound_or_outside_requests(self):
        def unavailable(_):
            self.fail("Abstention should happen before retrieval")

        for question, expected in (
            ("What does receipt status zero mean? Also tell me my wallet balance.", "UNCERTAIN"),
            ("What does receipt status zero mean on Solana and Ethereum?", "UNCERTAIN"),
            ("Explain Bitcoin block rewards.", "OUT_OF_SCOPE"),
            ("این وضعیت یعنی چی؟", "UNCERTAIN"),
        ):
            with self.subTest(question=question):
                result, _, _, _ = self.gate.assess(question, unavailable)
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["citations"], [])

    def test_persian_digit_normalization_and_fail_closed_backend(self):
        result = self.assess("وضعیت ۰ در رسید تراکنش اتریوم چه معنایی دارد؟", [self.receipt])
        self.assertEqual(result["status"], "SUPPORTED")

        def unavailable(_):
            raise TimeoutError

        result, _, _, _ = self.gate.assess(STATUS_QUERY, unavailable)
        self.assertEqual((result["status"], result["reason"]), ("UNCERTAIN", "retrieval_unavailable"))
        self.assertEqual(result["citations"], [])


if __name__ == "__main__":
    unittest.main()

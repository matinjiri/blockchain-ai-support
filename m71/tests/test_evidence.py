import json
import unittest
from datetime import date
from time import perf_counter
from unittest.mock import Mock

from m3_rag.binance_corpus import CORPUS, SNAPSHOT, reviewed_chunks
from m7.privacy import retained

from m71.agent import Agent, documentation_prose
from m71.corpus import evidence
from m71.relevance import numbers, relevant


def candidate(section, text, **fields):
    return {"section_id": section, "section_title": section, "text": text, "chunk_id": section,
            "source_url": "https://www.binance.com/en/fee/trading", "cosine_similarity": 0.72,
            "corpus": CORPUS, **fields}


def structured(**data):
    return {"content": json.dumps(data)}


def retrieval():
    return {"tool_calls": [{"function": {"name": "search_binance_docs", "arguments": {"query": "Spot commission"}}}]}


class EvidenceTests(unittest.TestCase):
    def test_supplement_keeps_every_pinned_base_note(self):
        _, expanded = evidence()
        original = reviewed_chunks(json.loads(SNAPSHOT.read_bytes()))
        self.assertEqual(expanded[:len(original)], original)
        self.assertGreater(len(expanded), len(original))

    def test_relevance_can_reject_the_highest_cosine_item(self):
        model = Mock()
        model.chat.return_value = structured(ids=["C2"])
        unrelated = candidate("off-topic", "Withdrawal address guidance")
        applicable = candidate("fee", "The regular Spot commission is 0.1%.")
        applicable["cosine_similarity"] = 0.61
        context = {"question": "کارمزدش چقدره؟", "earlier_user_turns": ["کارمزد معامله اسپات بایننس"]}
        self.assertEqual(relevant(model, context, [unrelated, applicable], perf_counter() + 10), [applicable])
        messages, _, _ = model.chat.call_args.args
        self.assertEqual(json.loads(messages[-1]["content"])["question"], context["question"])
        self.assertEqual(json.loads(messages[-1]["content"])["earlier_user_turns"], context["earlier_user_turns"])

    def test_expired_fee_snapshot_and_invented_relevance_id_are_excluded(self):
        model = Mock()
        model.chat.return_value = structured(ids=["C1"])
        stale = candidate("old-fee", "Fees", review_by="2026-12-06")
        live = candidate("fresh-fee", "Fees", review_by="2027-01-01")
        context = {"question": "What is the fee?", "earlier_user_turns": []}
        self.assertEqual(relevant(model, context, [stale, live], perf_counter() + 10, today=date(2026, 12, 7)), [])
        self.assertEqual(model.chat.call_args.kwargs["schema"]["properties"]["ids"]["items"]["enum"], ["C2"])

    def test_percentages_normalize_persian_digits_but_keep_units(self):
        self.assertEqual(numbers("۰٫۱۰۰٪"), numbers("0.1%"))
        self.assertNotEqual(numbers("۰٫۱۰۰"), numbers("0.1%"))
        self.assertEqual(numbers("۱٬۰۰۰"), numbers("1,000"))
        self.assertEqual(numbers("۱. مرحلهٔ اول\n2) ۰٫۱ درصد"), numbers("0.1 percent"))

    def setup_turn(self, text, *verdicts, question="What is Binance's standard Spot fee?",
                   source="The standard Spot commission is 0.100%."):
        model, docs = Mock(), Mock()
        docs.search.return_value = [candidate("binance/spot-standard-rate", source)]
        model.chat.side_effect = [retrieval(), structured(ids=["C1"]), {"content": text}, *verdicts]
        result = Agent(model, docs).ask(question)
        return result, model

    def test_invented_number_is_withheld_before_semantic_check(self):
        result, model = self.setup_turn("The standard fee is 0.25%. [[S1]]")
        self.assertEqual(result["agent_status"], "abstained")
        self.assertFalse(result["citations"])
        self.assertNotIn("0.25%", result["answer"])
        self.assertIn("unsupported_number", result["validation"])
        self.assertEqual(model.chat.call_count, 3)

    def test_semantic_contradiction_is_withheld_even_with_a_real_number(self):
        result, _ = self.setup_turn("The fee for Futures is 0.1%. [[S1]]", structured(support="unsupported", ids=[]))
        self.assertEqual(result["agent_status"], "abstained")
        self.assertFalse(result["citations"])

    def test_supported_partial_response_has_only_accepted_citations(self):
        response = structured(support="partial", ids=["S1"], answered_part="What is Binance's standard Spot fee",
                              missing_part="what rate will my account pay")
        result, _ = self.setup_turn("The regular Spot fee is 0.1%. [[S1]]", response,
                                    question="What is Binance's standard Spot fee, and what rate will my account pay?")
        self.assertEqual(result["agent_status"], "partial")
        self.assertIn("0.1%", result["answer"])
        self.assertEqual(result["citations"][0]["section_id"], "binance/spot-standard-rate")

    def test_partial_citation_requires_two_distinct_requested_parts(self):
        response = structured(support="partial", ids=["S1"], answered_part="What is Binance's standard Spot fee",
                              missing_part="Binance's standard Spot fee")
        result, _ = self.setup_turn("The regular Spot fee is 0.1%. [[S1]]", response)
        self.assertEqual(result["agent_status"], "abstained")
        self.assertEqual(result["citations"], [])
        self.assertIn("no_distinct_supported_part", result["validation"])

    def test_missing_model_marker_requires_independent_support_before_citation(self):
        result, _ = self.setup_turn("The regular Spot fee is 0.1%.", structured(support="supported", ids=["S1"]))
        self.assertEqual(result["agent_status"], "answered")
        self.assertEqual(result["citations"][0]["section_id"], "binance/spot-standard-rate")

    def test_prose_removes_groups_of_source_markers(self):
        self.assertEqual(documentation_prose("Public guidance. [[S1], [S2]]\nSources: [[S2]]"), "Public guidance.")

    def test_verified_chain_is_rendered_by_the_worker_instead_of_draft_repetition(self):
        draft = "The receipt for HASH_1 says success.\n\nThe Ethereum status field indicates execution outcome. [[S1]]"
        self.assertEqual(documentation_prose(draft, verified_chain=True),
                         "The Ethereum status field indicates execution outcome.")

    def test_irrelevant_source_never_reaches_publication(self):
        model, docs = Mock(), Mock()
        docs.search.return_value = [candidate("wrong", "Withdrawal fee policy")]
        model.chat.side_effect = [retrieval(), structured(ids=[]), {"content": "Here is the answer. [[S1]]"}]
        result = Agent(model, docs).ask("What is the Binance Spot fee?")
        self.assertEqual(result["agent_status"], "abstained")
        self.assertFalse(result["citations"])
        self.assertIn("no_relevant_evidence", result["validation"])

    def test_ordinary_conversation_needs_no_validator(self):
        model, docs = Mock(), Mock()
        model.chat.return_value = {"content": "سلام! خوش اومدی."}
        result = Agent(model, docs).ask("سلام دوست عزیز")
        self.assertEqual(result["agent_status"], "answered")
        self.assertEqual(model.chat.call_count, 1)
        docs.search.assert_not_called()

    def test_opt_in_trace_redaction_masks_account_numbers_and_email(self):
        raw = "email test@example.com, phone +1 (212) 555-0134, fee 0.10%"
        redacted = retained(raw)
        self.assertNotIn("test@example.com", redacted)
        self.assertNotIn("555-0134", redacted)
        self.assertIn("0.10%", redacted)

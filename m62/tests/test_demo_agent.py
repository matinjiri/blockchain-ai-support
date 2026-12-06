import unittest
from unittest.mock import Mock

from m62.agent import Agent
from m62.context import arguments, masked, split, tool_hint
from m62.grounding import (
    Answer, Review, Social, Translation, grounded, persian_translation, relevant_outcome,
    safe_social, sentences, translate_witness, valid_claim,
)

FIRST = "0x" + "a" * 64
SECOND = "0x" + "b" * 64
ADDRESS = "0x" + "c" * 40
TOKEN = "0x" + "d" * 40


class ContextTests(unittest.TestCase):
    def test_latest_user_transaction_wins(self):
        recent = [masked(f"Check transaction {value}")[1] for value in (SECOND, FIRST)]
        self.assertEqual(arguments("calculate_transaction_fee", "its fee", {}, recent, {}),
                         {"transaction_hash": SECOND})

    def test_two_compatible_subjects_in_one_turn_require_clarification(self):
        _, group = masked(f"Transaction {FIRST} and transaction {SECOND}")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            arguments("get_transaction_receipt", "that same one", {}, [group], {})

    def test_incompatible_recent_subject_does_not_jump_back_to_older_hash(self):
        recent = [masked("Show block 11")[1], masked(f"Check transaction {SECOND}")[1]]
        self.assertEqual(tool_hint("its fee", {}, recent, {}), "calculate_transaction_fee")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            arguments("calculate_transaction_fee", "its fee", {}, recent, {})

    def test_retains_typed_block_number_from_persian_history(self):
        self.assertEqual(arguments("get_block", "هش همون بلوک", {}, [masked("بلوک ۱۹")[1]], {}), {"block": 19})

    def test_token_contract_roles_do_not_follow_address_order(self):
        text, group = masked(f"Token contract {TOKEN}, wallet {ADDRESS}")
        self.assertEqual(arguments("get_token_balance", text, group, [], {}),
                         {"address": ADDRESS, "token_address": TOKEN})

    def test_block_hash_cannot_bind_as_transaction(self):
        text, group = masked(f"Block hash {FIRST}")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            arguments("get_transaction_status", text, group, [], {})

    def test_hybrid_split_preserves_noun_conjunction(self):
        self.assertEqual(split("Check receipt and logs, and explain Ethereum blocks."),
                         ["Check receipt and logs", "explain Ethereum blocks."])

    def test_invalid_number_is_not_interpreted_as_block_height(self):
        text, group = masked("block 3.5")
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            arguments("get_block", text, group, [], {})


class GateTests(unittest.TestCase):
    def test_social_renderer_releases_only_safe_fragments(self):
        self.assertEqual(safe_social("Glad to help! Fees are always free."), "Glad to help!")
        self.assertEqual(safe_social("سلام! تغییرات اجرا بعد از ریورت باقی می‌مانند."), "سلام!")
        self.assertEqual(safe_social("درود\nچطور می‌توانم کمک کنم؟"), "درود\nچطور می‌توانم کمک کنم؟")

    def test_no_citations_come_from_model_links_or_unknown_ids(self):
        docs = Mock()
        docs.search.return_value = [{"section_id": "a", "section_title": "Fee",
                                     "text": "After inclusion, the base fee is burned and removed from circulation."}]
        model = Mock()
        model.ask.side_effect = [Answer(source="S9"), Review(supported=False, answers_question=False)]
        self.assertEqual(grounded(model, docs, "What happens to the base fee?", "en", 0), ("", [], 1))

    def test_review_must_verify_support_and_relevance(self):
        docs = Mock()
        docs.search.return_value = [{"section_id": "a", "section_title": "Fee",
                                     "text": "After inclusion, the base fee is burned and removed from circulation."}]
        model = Mock()
        model.ask.side_effect = [Answer(source="S1"),
                                 Review(supported=True, answers_question=False)]
        self.assertEqual(grounded(model, docs, "Who receives the base fee?", "en", 0), ("", [], 1))
        self.assertEqual(model.ask.call_count, 2)

    def test_exchange_note_cannot_substitute_for_explicit_protocol_question(self):
        docs, model = Mock(), Mock()
        docs.search.return_value = [{"section_id": "binance/a", "section_title": "Receipt status",
                                     "corpus": "binance_support",
                                     "text": "A withdrawal in progress can appear as pending in the account."}]
        self.assertEqual(grounded(model, docs, "Explain Ethereum receipt status?", "en", 0), ("", [], 1))
        model.ask.assert_not_called()

    def test_uncited_number_blocks_even_permissive_review(self):
        self.assertFalse(valid_claim("The base fee burns 30 tokens.", "The base fee is burned."))
        self.assertFalse(valid_claim("...", "The base fee is burned."))

    def test_persian_grounding_rejects_corrupt_script_and_reversed_failure(self):
        self.assertFalse(persian_translation("تغییر م承諾 رخ داد.", "Execution failed."))
        self.assertFalse(persian_translation("اجرا موفق بود.", "Execution failed."))
        self.assertFalse(persian_translation("مستند انگلیسی: Ethereum state changes are rolled back.", "State changes are rolled back."))

    def test_persian_witness_uses_bounded_retry_after_language_drift(self):
        model = Mock()
        model.ask.side_effect = [Translation(claim="当区块创建时"), Translation(claim="کارمزد پایه سوزانده می‌شود.")]
        quote = "The base fee is burned."
        self.assertEqual(translate_witness(model, "کارمزد چه می‌شود؟", quote, 0), "کارمزد پایه سوزانده می‌شود.")
        self.assertEqual([call.args[0] for call in model.ask.call_args_list], ["translate", "translate_retry"])

    def test_outcome_question_excludes_calculation_and_unrelated_actor(self):
        subject = {"base", "fee"}
        self.assertTrue(relevant_outcome("When the block is created the base fee is burned.", subject))
        self.assertTrue(relevant_outcome('When the block is created the base fee is "burned".', subject))
        self.assertFalse(relevant_outcome("The base fee is calculated from the previous block.", subject))
        self.assertFalse(relevant_outcome("The sender is refunded the difference from the base fee.", subject))

    def test_outcome_without_amount_discards_an_illustrative_monetary_value(self):
        direct = 'When the block is created the base fee is "burned", removing it from circulation.'
        row = {"section_title": "Base fee", "text": "The base fee of 0.42 ETH is burned. " + direct}
        result = sentences([row], "base fee", subject={"base", "fee"})
        self.assertEqual([quote for quote, _ in result.values()], [direct])

    def test_social_agent_needs_no_evidence_or_semantic_reviewer(self):
        docs, model, rpc = Mock(), Mock(), Mock()
        model.ask.return_value = Social(reply="Good evening! How can I help?")
        result = Agent(model=model, docs=docs, chain=rpc).ask("Good evening!")
        self.assertEqual(result["agent_status"], "answered")
        self.assertEqual(model.ask.call_args.args[0], "social")
        docs.search.assert_not_called()
        rpc.assert_not_called()

    def test_hybrid_remains_partial_when_documentation_fails(self):
        docs, model, rpc = Mock(), Mock(), Mock()
        docs.search.return_value = []
        model.ask.return_value = Answer(source="")
        rpc.return_value = [{"text": "Execution fee (wei): 42000", "data": {
            "transaction_status": "SUCCESS", "execution_status": "OK", "verification_status": "VERIFIED",
        }}]
        result = Agent(model=model, docs=docs, chain=rpc).ask(
            f"What fee was paid on transaction {FIRST}, and explain the base fee."
        )
        self.assertEqual(result["agent_status"], "partial")
        self.assertIn("42000", result["answer"])
        self.assertEqual([row["status"] for row in result["coverage"]], ["answered", "abstained"])

    def test_write_with_read_clause_is_stopped_before_backends(self):
        model, docs, rpc = Mock(), Mock(), Mock()
        result = Agent(model=model, docs=docs, chain=rpc).ask(f"Send 1 ETH and check transaction {FIRST}.")
        self.assertEqual(result["agent_status"], "abstained")
        model.ask.assert_not_called()
        docs.search.assert_not_called()
        rpc.assert_not_called()


if __name__ == "__main__":
    unittest.main()

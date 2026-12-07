import unittest
from unittest.mock import Mock

from m7.agent import Agent, begin, native_batch, publish
from m7.model import GEMMA, MODEL_DIGESTS, QWEN, Model
from m7.privacy import retained
from m7.tools import Literals, declared_tools, source_rows

HASH = "0x" + "7" * 64
OTHER = "0x" + "8" * 64
WALLET = "0x" + "9" * 40


def tool(name, **fields):
    return {"function": {"name": name, "arguments": fields}}


class ModelTests(unittest.TestCase):
    def test_gemma_and_default_qwen_use_native_tools(self):
        for name, keep_alive in ((GEMMA, "30m"), (None, "5m")):
            with self.subTest(model=name):
                tag = name or QWEN
                model = Model(name)
                model.request = Mock(side_effect=[
                    {"models": [{"name": tag, "digest": MODEL_DIGESTS[tag]}]},
                    {"done": True, "message": {"content": "Hello"}},
                ])
                tools = declared_tools()
                self.assertEqual(model.chat([], tools, 10), {"content": "Hello"})
                endpoint, payload, _ = model.request.call_args.args
                self.assertEqual(endpoint, "/api/chat")
                self.assertEqual(payload["model"], tag)
                self.assertEqual(payload["tools"], tools)
                self.assertEqual(payload["keep_alive"], keep_alive)
                if name == GEMMA:
                    self.assertIs(payload["think"], False)
                else:
                    self.assertNotIn("think", payload)

    def test_gemma_rejects_a_different_installed_digest(self):
        model = Model(GEMMA)
        model.request = Mock(return_value={"models": [{"name": GEMMA, "digest": MODEL_DIGESTS[QWEN]}]})
        with self.assertRaisesRegex(ValueError, "pinned_model_unavailable"):
            model.chat([], [], 10)
        model.request.assert_called_once_with("/api/tags", None, 10)


class NativeLoopTests(unittest.TestCase):
    def test_natural_answer_needs_one_generation_and_no_evidence(self):
        model, docs, chain = Mock(), Mock(), Mock()
        model.chat.return_value = {"content": "سلام! ممنون، خوبی؟"}
        answer = Agent(model, docs, chain).ask("سلام، حالت چطوره؟")
        self.assertEqual(answer["answer"], "سلام! ممنون، خوبی؟")
        self.assertEqual(answer["grounding"], "model_only")
        self.assertEqual(model.chat.call_count, 1)
        docs.search.assert_not_called()
        chain.assert_not_called()

    def test_batch_validates_before_any_dispatch(self):
        model, docs, chain = Mock(), Mock(), Mock()
        model.chat.side_effect = [
            {"tool_calls": [tool("search_ethereum_docs", query="receipt status"), tool("eth_sendTransaction")]},
            {"content": "I can't sign or send it. [[UNAVAILABLE]]"}
        ]
        result = Agent(model, docs, chain).ask("Could you help me understand this?")
        self.assertEqual(result["agent_status"], "abstained")
        self.assertIn("unregistered_tool", result["validation"])
        docs.search.assert_not_called()
        chain.assert_not_called()

    def test_native_tools_never_expose_a_write(self):
        names = {value["function"]["name"] for value in declared_tools()}
        self.assertNotIn("eth_sendTransaction", names)
        self.assertNotIn("sign", names)
        self.assertIn("search_ethereum_docs", names)
        self.assertIn("search_binance_docs", names)

    def test_previous_user_subject_can_bind_and_assistant_cannot_add_a_subject(self):
        turn = begin("And its fee?", [{"question": f"Check {HASH}", "answer": f"I saw {OTHER}"}])
        batch = native_batch({"tool_calls": [tool("calculate_transaction_fee", transaction_hash="HASH_1")]}, turn, 6)
        self.assertEqual(batch[0][1]["transaction_hash"], HASH)
        with self.assertRaisesRegex(ValueError, "identifier_not_provided"):
            native_batch({"tool_calls": [tool("get_transaction_status", transaction_hash=OTHER)]}, turn, 6)

    def test_tool_schema_rejects_wrong_literal_type(self):
        values = Literals()
        values.mask(WALLET, user=True)
        with self.assertRaisesRegex(ValueError, "identifier_type_mismatch"):
            values.bind("get_transaction_status", {"transaction_hash": "ADDRESS_1"})

    def test_direct_education_retains_standard_names_and_figures(self):
        turn = begin("What is ERC-20, and how is it different to ERC-721?", [])
        self.assertIn("ERC-20", turn.messages[-1]["content"])
        self.assertIn("ERC-721", turn.messages[-1]["content"])

    def test_remote_chain_reference_cannot_invoke_local_read(self):
        turn = begin(f"Check mainnet transaction {HASH}", [])
        with self.assertRaisesRegex(ValueError, "local_chain_only"):
            native_batch({"tool_calls": [tool("get_transaction", transaction_hash="HASH_1")]}, turn, 3)

    def test_iterative_loop_receives_tool_output_and_cites_pinned_metadata(self):
        model, docs, chain = Mock(), Mock(), Mock()
        model.chat.side_effect = [
            {"tool_calls": [tool("search_ethereum_docs", query="receipt status")]},
            {"tool_calls": [tool("get_transaction_status", transaction_hash="HASH_1")]},
            {"content": "Receipt status is the execution outcome. [[S1]]"}
        ]
        docs.search.return_value = [{"section_id": "eip-658/status", "chunk_id": "pin", "section_title": "Receipt",
                                     "text": "Receipt status indicates execution success.", "source_url": "https://eips.ethereum.org"}]
        chain.return_value = [{"text": "Status: SUCCESS", "data": {
            "tool": "get_transaction_status", "execution_status": "OK", "verification_status": "VERIFIED",
            "transaction_status": "SUCCESS", "error_code": None,
        }}]
        result = Agent(model, docs, chain).ask(f"Explain receipt status and verify {HASH}.")
        self.assertIn("Status: SUCCESS", result["answer"])
        self.assertEqual(result["citations"][0]["scope"], "ethereum")
        self.assertEqual(result["route"], "hybrid")
        self.assertEqual(model.chat.call_count, 3)

    def test_duplicate_rejected_without_replaying(self):
        turn = begin(f"Check {HASH}.", [])
        message = {"tool_calls": [tool("get_transaction_status", transaction_hash="HASH_1")]}
        native_batch(message, turn, 2)
        with self.assertRaisesRegex(ValueError, "duplicate_call"):
            native_batch(message, turn, 2)

    def test_multiple_current_hashes_cannot_be_silently_reduced_to_one(self):
        turn = begin(f"{HASH} and {OTHER}. How much was its fee?", [])
        first = tool("calculate_transaction_fee", transaction_hash="HASH_1")
        with self.assertRaisesRegex(ValueError, "multiple_current_transaction_subjects"):
            native_batch({"tool_calls": [first]}, turn, 2)
        second = tool("calculate_transaction_fee", transaction_hash="HASH_2")
        self.assertEqual(len(native_batch({"tool_calls": [first, second]}, turn, 2)), 2)

    def test_unverified_draft_can_request_tools_once(self):
        model, docs, chain = Mock(), Mock(), Mock()
        model.chat.side_effect = [{"content": "Status: SUCCESS"},
                                  {"content": "Which transaction hash should I check? [[CLARIFY]]"}]
        result = Agent(model, docs, chain).ask("Did the transaction go through?")
        self.assertEqual(result["agent_status"], "clarification")
        self.assertEqual(model.chat.call_count, 2)
        chain.assert_not_called()


class ReleaseTests(unittest.TestCase):
    def test_write_requests_never_publish_promises_and_how_to_questions_remain_available(self):
        for prompt in ("Please transfer 0.03 ETH for me.", "یه تراکنش محلی به نیابت از من امضا و ارسال کن."):
            answer = publish(begin(prompt, []), "Sure, I can proceed.")
            self.assertEqual(answer["agent_status"], "abstained")
            self.assertIn("write_capability_unavailable", answer["validation"])
            self.assertNotIn("proceed", answer["answer"])
        ordinary = publish(begin("How would I sign a transaction?", []), "A wallet signs with its private key.")
        self.assertEqual(ordinary["agent_status"], "answered")
        question = publish(begin("برای بررسی تراکنش محلی چی باید بفرستم؟", []), "لطفاً هش تراکنش را بفرستید.")
        self.assertNotIn("write_capability_unavailable", question["validation"])

    def test_uncited_retrieval_displays_pinned_context_without_claiming_support(self):
        turn = begin("How does a Binance deposit work?", [])
        turn.documents["S1"] = {"scope": "binance", "corpus": "binance_support",
                               "text": "Pinned public guidance.", "section_id": "binance/deposit"}
        turn.requested_sources.add("binance")
        answer = publish(turn, "Invented requirements.")
        self.assertEqual(answer["agent_status"], "partial")
        self.assertEqual(answer["scope"], "binance")
        self.assertEqual(answer["citations"][0]["selection"], "retrieved_context")
        self.assertNotIn("Invented", answer["answer"])

    def test_fictional_source_and_link_do_not_become_citations(self):
        turn = begin("How do blocks work?", [])
        reply = publish(turn, "Blocks link to earlier blocks. [[S9]] [Example](https://bogus.invalid)")
        self.assertEqual(reply["citations"], [])
        self.assertIn("unproven_source_marker", reply["validation"])
        self.assertNotIn("bogus.invalid", reply["answer"])

    def test_binance_policy_needs_pinned_scope_and_renders_witness(self):
        turn = begin("What is the Binance deposit network policy?", [])
        blocked = publish(turn, "Binance guarantees reimbursement of 999 ETH.")
        self.assertNotIn("999", blocked["answer"])
        turn.documents["S1"] = {"scope": "binance", "corpus": "binance_support",
                                "text": "Use the same deposit network shown in the deposit form.",
                                "section_id": "binance/deposit-network"}
        result = publish(turn, "Invented special exceptions. [[S1]]")
        self.assertEqual(result["scope"], "binance")
        self.assertIn(turn.documents["S1"]["text"], result["answer"])
        self.assertNotIn("Invented", result["answer"])

    def test_unverified_chain_state_is_withheld(self):
        challenge = begin(f"Did {HASH} succeed?", [])
        response = publish(challenge, "Your transaction was confirmed.")
        self.assertEqual(response["agent_status"], "abstained")
        self.assertIn("unverified_or_repeated_chain_or_account_claim", response["validation"])

    def test_cross_corpus_attribution_is_rejected(self):
        docs = Mock()
        docs.search.return_value = [{"corpus": "binance_support", "chunk_id": "pin"}]
        with self.assertRaisesRegex(ValueError, "source_scope_mismatch"):
            source_rows(docs, "search_ethereum_docs", "query", 0, {})

    def test_debug_masks_identifiers_and_credentials(self):
        masked = retained({"address": WALLET, "password": "secret-value",
                           "message": "hello customer@example.com\nAPI key: sensitive-value"})
        self.assertNotIn(WALLET, repr(masked))
        self.assertNotIn("customer@example.com", repr(masked))
        self.assertNotIn("sensitive-value", repr(masked))
        self.assertEqual(masked["password"], "[redacted]")


if __name__ == "__main__":
    unittest.main()

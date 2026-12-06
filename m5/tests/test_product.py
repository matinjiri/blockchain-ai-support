from threading import Event
from unittest import TestCase
from unittest.mock import Mock

from fastapi.testclient import TestClient
from pydantic import ValidationError

from m5.api import Review, app
from m5.services import AgentService, response_status


class ProductTests(TestCase):
    def test_admin_api_and_cross_origin_write_are_protected(self):
        client = TestClient(app)
        self.assertEqual(client.get("/api/admin/conversations").status_code, 401)
        self.assertEqual(client.get("/api/admin/evaluation").status_code, 401)
        self.assertEqual(client.get("/api/admin/health").status_code, 401)
        self.assertEqual(client.post("/api/conversations", json={}, headers={"Origin": "https://example.test"}).status_code, 403)

    def test_review_requires_explicit_scores_and_critical_comment(self):
        scores = dict(factual=0, complete=5, clarity=3, grounding=2, critical=False)
        self.assertEqual(Review(**scores).factual, 0)
        with self.assertRaises(ValidationError):
            Review(**{**scores, "grounding": None})
        with self.assertRaises(ValidationError):
            Review(**{**scores, "critical": True})

    def test_stages_distinguish_abstention_clarification_and_partial(self):
        base = {"retrieval": None, "m2": None, "state_boundary": {"local_chain_observation": "NOT_VERIFIED"}}
        self.assertEqual(response_status(base), "abstained")
        self.assertEqual(response_status({**base, "m2": {"action": "hash"}}), "clarification")
        gate = {"status": "UNCERTAIN", "reason": "retrieval_deadline_exceeded"}
        self.assertEqual(response_status({**base, "retrieval": gate}), "timeout")
        self.assertEqual(response_status({"retrieval": gate, "m2": {"action": "tools"},
                                          "state_boundary": {"local_chain_observation": "VERIFIED"}}), "partial")

    def test_deadline_keeps_late_evidence_out_of_the_response(self):
        stored_timeout, release = Event(), Event()
        store = Mock()
        store.finish.side_effect = lambda _, status, *_args, **_kwargs: stored_timeout.set() if status == "timeout" else None
        worker = AgentService(store, deadline=0.04)
        worker.agent = Mock()
        worker.agent.ask.side_effect = lambda _: release.wait(1) and {"request_id": "late-trace", "answer": "late"}
        try:
            worker.start("turn", "question")
            self.assertTrue(stored_timeout.wait(1))
        finally:
            release.set()
            worker.close()
        self.assertTrue(all(call.args[1] == "timeout" and not call.kwargs.get("result")
                            for call in store.finish.call_args_list))
        store.link_late_trace.assert_called_once_with("turn", "late-trace")

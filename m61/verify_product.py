"""Exercise the unchanged FastAPI contract and real PostgreSQL history in temp tables."""
from contextlib import contextmanager
import json
from time import perf_counter, sleep
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from m5 import api
from m5.services import AgentService
from m5.store import Store

from .agent import Agent
from .contracts import Action, Plan, Verdict


class TemporaryStore(Store):
    def __init__(self, connection):
        super().__init__(None)
        self.connection = connection
        self.initialized = True

    @contextmanager
    def query(self):
        yield self.connection


def main():
    with Store(api.ENV["M5_DATABASE_PASSWORD"]).connect() as connection:
        connection.execute("create temp table conversations (like public.conversations including all) on commit drop")
        connection.execute("create temp table turns (like public.turns including all) on commit drop")
        # Keep chronological API ordering inside the rollback-only test transaction.
        connection.execute("alter table turns alter column created_at set default clock_timestamp()")
        store = TemporaryStore(connection)
        service = AgentService(store, mode="m61")
        model, chain = Mock(), Mock(return_value=[{"text": "Execution fee (wei): 42000", "data": {
            "tool": "calculate_transaction_fee", "execution_status": "OK", "verification_status": "VERIFIED",
            "transaction_status": "SUCCESS", "error_code": None,
        }}])
        model.ask.side_effect = [
            Plan(decision="converse", actions=[], message="Hi, how can I help?"),
            Verdict(labels=["nonfactual"]),
            Plan(decision="tools", message="", actions=[
                Action(name="calculate_transaction_fee", arguments={"transaction_hash": "HASH_1"}),
            ]),
            Plan(decision="clarify", actions=[], message="Which transaction do you mean?"),
            Verdict(labels=["nonfactual"]),
        ]
        service.experimental = Agent(model, Mock(), chain)
        default_mode = api.agent.mode
        with patch.object(api, "store", store), patch.object(api, "agent", service), TestClient(api.app) as client:
            first = client.post("/api/conversations", json={"language": "en"})
            first.raise_for_status()
            conversation = first.json()["id"]

            def turn(conv, question):
                current = str(uuid4())
                submit = client.post(f"/api/conversations/{conv}/turns",
                                     json={"id": current, "question": question, "locale": "en"})
                submit.raise_for_status()
                deadline = perf_counter() + 10
                while perf_counter() < deadline:
                    detail = client.get(f"/api/conversations/{conv}")
                    detail.raise_for_status()
                    row = next(item for item in detail.json()["turns"] if item["id"] == current)
                    if row["status"] != "pending":
                        return row
                    sleep(0.05)
                raise TimeoutError("API turn did not finish")

            identity = "0x" + "9" * 64
            first_answer = turn(conversation, "Can we talk about " + identity + "?")
            assert first_answer["status"] == "answered"
            follow = turn(conversation, "What was its fee?")
            assert follow["status"] == "answered" and "42000" in follow["answer"], follow["status"]
            assert chain.call_args.args[0][0]["arguments"]["transaction_hash"] == identity
            second = client.post("/api/conversations", json={"language": "en"}).json()["id"]
            assert turn(second, "What was its fee?")["status"] == "clarification"
            assert not model.ask.call_args_list[3].args[2]["history"]
            client.cookies.clear()
            assert client.get(f"/api/conversations/{conversation}").status_code == 404
            assert client.get("/api/admin/traces").status_code == 401
            assert service.store.history(conversation, uuid4(), follow["id"]) == []
        connection.rollback()
    print(json.dumps({"default_mode": default_mode, "opt_in_mode": "m61", "postgresql": "live_temp_tables_rolled_back",
                      "prior_turn_binding": "verified_with_mock_model_and_chain",
                      "same_owner_conversation_isolation": "verified", "different_owner_access": "404",
                      "admin_authentication_required": True}))


if __name__ == "__main__":
    main()

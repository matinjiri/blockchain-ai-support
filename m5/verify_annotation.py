"""Verify the M5 review endpoint using a separate database, a synthetic trace and test-only score names."""
from datetime import datetime, UTC
import json
from time import sleep
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from m4.evaluate import pages
from m4.langfuse import Langfuse
from m4.telemetry import attr, capture, span
from m5.api import app
from m5.config import settings
from m5.store import Store

TEST_ENVIRONMENT = "m5-isolated-test"
TEST_DATABASE = "product_verification"


class IsolatedLangfuse:
    """Keep the original annotation transport and segregate test names and environment."""
    def __init__(self):
        self.delegate = Langfuse()

    def call(self, endpoint, data=None, params=None, **options):
        if endpoint == "/api/public/score-configs" and data is None:
            response = self.delegate.call(endpoint, params=params, **options)
            for row in response["data"]:
                if row["name"].startswith("m5_test_human_"):
                    row["name"] = row["name"].replace("m5_test_", "m43_", 1)
                elif row["name"].startswith("m43_human_"):
                    row["name"] = "excluded_genuine_score"
            return response
        if data and endpoint == "/api/public/score-configs":
            saved = self.delegate.call(endpoint, {**data, "name": self.test_name(data["name"]),
                                                   "description": "Synthetic M5 integration test only."}, **options)
            return {**saved, "name": data["name"]}
        if data and endpoint == "/api/public/scores":
            data = [{**score, "name": self.test_name(score["name"]), "environment": TEST_ENVIRONMENT,
                     "comment": "Synthetic score from the isolated M5 integration test."} for score in data]
        return self.delegate.call(endpoint, data, params=params, **options)

    @staticmethod
    def test_name(name):
        return "m5_test_" + name.removeprefix("m43_")


def verify():
    config = settings()
    server = Store(config["M5_DATABASE_PASSWORD"], "postgres")
    connection = server.connect()
    with connection:
        connection.autocommit = True
        if connection.execute("select 1 from pg_database where datname=%s", (TEST_DATABASE,)).fetchone() is None:
            connection.execute("create database product_verification")
    isolated = Store(config["M5_DATABASE_PASSWORD"], TEST_DATABASE)
    isolated.initialize()
    id_ = "m5-isolated-" + uuid4().hex[:8]
    trace = uuid4().hex
    started = datetime.now(UTC).isoformat()
    client = Langfuse()
    with capture() as recorder:
        with span("m5.isolated.review-test", "agent") as private:
            private.update(m43_case_id=id_, output={"synthetic": True})
    bundle = recorder.bundle(trace)
    row = bundle["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
    row["attributes"] = [field for field in row["attributes"] if field["key"] != "langfuse.environment"]
    row["attributes"].append(attr("langfuse.environment", TEST_ENVIRONMENT))
    client.traces(bundle)
    with isolated.query() as conn:
        conn.execute("insert into review_cases values (%s, %s, %s, %s)", (
            id_, 1000, Jsonb({"category": "isolated test", "register": "synthetic", "question": "Integration probe"}),
            Jsonb({"request_id": trace, "answer": "Synthetic test fixture"})))
    for _ in range(10):
        have = client.call("/api/public/v2/observations", params={"traceId": trace, "fromStartTime": started})
        if any(row["traceId"] == trace for row in have["data"]):
            break
        sleep(1)
    else:
        raise RuntimeError("The isolated trace was not visible")

    with patch("m5.api.store", isolated), patch("m5.api.agent", Mock()), patch("m5.services.Langfuse", IsolatedLangfuse):
        with TestClient(app) as browser:
            credentials = {"username": config["M5_ADMIN_USERNAME"], "password": config["M5_ADMIN_PASSWORD"]}
            assert browser.post("/api/admin/login", json=credentials).status_code == 200
            body = {"factual": 0, "complete": 5, "clarity": 4, "grounding": 3,
                    "critical": True, "comments": "Simulated critical error for annotation plumbing."}
            response = browser.put(f"/api/admin/evaluation/{id_}/review", json=body)
            assert response.json() == {"sync_state": "synced", "annotations": 5}, response.text
            repeat = browser.put(f"/api/admin/evaluation/{id_}/review", json=body)
            assert repeat.json() == response.json(), repeat.text
    for _ in range(12):
        matched = list(pages(client, "/api/public/v3/scores", traceId=trace, environment=TEST_ENVIRONMENT,
                             fields="subject", fromTimestamp=started))
        if len(matched) == 5:
            break
        sleep(1)
    assert len(matched) == 5
    assert all(r["source"] == "ANNOTATION" and r["name"].startswith("m5_test_human_") for r in matched)
    assert len({r["id"] for r in matched}) == 5
    return {"annotations_verified": len(matched), "repeated_submission_deduplicated": True,
            "trace_id": trace, "case": id_, "environment": TEST_ENVIRONMENT, "database": TEST_DATABASE}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))

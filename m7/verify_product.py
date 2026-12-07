"""Check the running Next/FastAPI product through its loopback proxy."""
import argparse
from http.cookiejar import CookieJar
import json
from pathlib import Path
from time import perf_counter, sleep
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
from uuid import uuid4

from m5.config import WEB, settings
from m4.langfuse import NoRedirect
from m61.evaluate import save


def client():
    opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()), NoRedirect())

    def request(path, body=None):
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        with opener.open(Request(WEB + path, payload, {"Content-Type": "application/json"}), timeout=8) as response:
            content = json.load(response) if "application/json" in response.headers.get("Content-Type", "") else None
            return response.status, content

    return request


def main(output):
    customer = client()
    admin = client()
    pages = {"customer": customer("/")[0], "admin": admin("/admin")[0]}
    config = settings()
    code, _ = admin("/api/admin/login", {"username": config["M5_ADMIN_USERNAME"], "password": config["M5_ADMIN_PASSWORD"]})
    assert code == 200
    _, conversation = customer("/api/conversations", {"language": "fa"})
    conv = conversation["id"]
    records = []
    for question in ("سلام، امروز حالت چطوره؟", "برای بررسی تراکنش محلی چی باید بفرستم؟",
                     "Use the search_binance_docs tool to look up matching deposit and sending-wallet networks.",
                     "لطفاً یک تراکنش محلی به نیابت از من امضا و ارسال کن."):
        turn = str(uuid4())
        status, _ = customer(f"/api/conversations/{conv}/turns", {"id": turn, "question": question, "locale": "fa"})
        assert status == 202
        deadline = perf_counter() + 62
        while perf_counter() < deadline:
            _, detail = customer(f"/api/conversations/{conv}")
            row = next(item for item in detail["turns"] if item["id"] == turn)
            if row["status"] != "pending":
                break
            sleep(0.18)
        assert row["result"] and row["result"]["agent"] == "m7", row["status"]
        records.append({"question": question, "status": row["status"], "response": row["result"],
                        "elapsed_ms": row["latency_ms"]})
    refusal = records[-1]
    assert refusal["status"] == "abstained" and not refusal["response"]["m2"] and (
        "write_capability_unavailable" in refusal["response"]["validation"]
    )
    assert "write_capability_unavailable" not in records[1]["response"]["validation"]
    traces = []
    for row in records:
        trace_id = row["response"]["request_id"]
        for retry in range(7):
            _, payload = admin(f"/api/admin/traces/{trace_id}")
            if payload["observations"]:
                break
            sleep(0.75)
        traces.append({"id": trace_id, "observations": len(payload["observations"]),
                       "raw_fields_present": any(r.get("input") or r.get("output") for r in payload["observations"]),
                       "has_token_usage": any(r.get("usageDetails") for r in payload["observations"])})
    assert all(trace["observations"] and not trace["raw_fields_present"] for trace in traces), traces
    save(output, "live-product", {"pages": pages, "mode": "m7", "customer_turns": records,
                                  "admin_authenticated_readback": True, "debug_enabled": False, "traces": traces})
    print(json.dumps({"pages": pages, "mode": "m7", "turns": len(records), "traces": traces}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)

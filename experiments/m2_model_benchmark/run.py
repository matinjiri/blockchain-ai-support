"""Run the sealed M2 suites with a temporary Ollama model override."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import sleep
from unittest.mock import patch
from urllib.request import Request, ProxyHandler, build_opener

from experiments.m2_intent_driven import benchmark as original
from experiments.m2_intent_driven.prompts import SYSTEM, response_schema
from experiments.m2_intent_driven.taxonomy import Proposal
from m2_agent.ollama_client import NoRedirect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output/m2-model-benchmark"
SEALED = ROOT / "output/m2-intent-driven"
TAGS = ("qwen3:4b", "qwen2.5:3b")
HTTP = build_opener(ProxyHandler({}), NoRedirect())


def api(path, data=None):
    url = "http://127.0.0.1:11434" + path
    request = Request(url, None if data is None else json.dumps(data).encode(),
                      headers={"Content-Type":"application/json"})
    with HTTP.open(request,timeout=90) as response:
        return json.load(response)


class Adapter(original.Model):
    """The production client and old timing tap still own transport and parsing."""

    def __init__(self, tag):
        super().__init__()
        self.tag = tag
        self.original_opener = self.opener
        self.opener = self

    def open(self, request, timeout):
        payload = json.loads(request.data)
        payload["model"] = self.tag
        if self.tag.startswith("qwen3:"):
            payload["think"] = False
        wire = Request(request.full_url, json.dumps(payload,ensure_ascii=False).encode(),
                       headers=dict(request.header_items()))
        return self.original_opener.open(wire,timeout)

    def chat(self,*args,**kwargs):
        try:
            return super().chat(*args,**kwargs)
        finally:
            telemetry = self.calls[-1]
            reply = (self.reply or {}).get("message",{})
            telemetry["raw_content"] = reply.get("content")
            telemetry["thinking_tokens_present"] = bool(reply.get("thinking"))
            telemetry["prompt_tokens"] = (self.reply or {}).get("prompt_eval_count")
            telemetry["tokens_per_second"] = (telemetry["output_tokens"] * 1000 / telemetry["eval_ms"]
                if telemetry["output_tokens"] is not None and telemetry["eval_ms"] else None)


def residency(tag):
    return next((item for item in api("/api/ps")["models"] if item["name"]==tag),None)


def idle(tag):
    if residency(tag) is None:
        return
    api("/api/generate", {"model":tag,"keep_alive":0})
    for _ in range(25):
        if residency(tag) is None:
            return
        sleep(0.2)
    raise RuntimeError(f"Model remained loaded after unload request: {tag}")


def performance(tag, directory):
    model = Adapter(tag)
    samples = []
    schema = response_schema(("H1",))
    for i in range(3):
        idle(tag)
        unloaded = residency(tag) is None
        try:
            message = model.chat(SYSTEM, "Was transaction H1 successful?",schema=schema,num_predict=180)
            Proposal.model_validate_json(message["content"])
            parsed = True
        except Exception as error:
            parsed = False
            print("Cold sample error",tag,i,type(error).__name__,flush=True)
        samples.append({**model.calls[-1], "unloaded_before":unloaded, "valid_intent":parsed,
                        "resident_after":residency(tag)})
    (directory/"cold-samples.json").write_text(json.dumps(samples,indent=2),encoding="utf-8")


def run(tag, suites, only_heldout):
    storage = OUT / tag.replace(":","-")
    storage.mkdir(exist_ok=True)
    manifest=SEALED/"fresh-dataset.json"
    checksum=(SEALED/"fresh-dataset.sha256").read_text().strip()
    assert sha256(manifest.read_bytes()).hexdigest()==checksum
    for source in (manifest, SEALED/"fresh-dataset.sha256"):
        target=storage/source.name
        if target.exists():
            assert source.read_bytes()==target.read_bytes()
        else:
            target.write_bytes(source.read_bytes())
    models=api("/api/tags")["models"]
    if tag not in {item["name"] for item in models}:
        raise RuntimeError(f"Local model is unavailable: {tag}")
    source_map=dict(original.SOURCES)
    if only_heldout:
        target=OUT/"heldout-dataset.json"
        digest=(OUT/"heldout-dataset.sha256").read_text().strip()
        assert sha256(target.read_bytes()).hexdigest()==digest
        source_map["heldout216"]=(str(target),"cases")
        heldout_storage=storage/"heldout"
        heldout_storage.mkdir(exist_ok=True)
        for source in (manifest,SEALED/"fresh-dataset.sha256"):
            expected=heldout_storage/source.name
            if expected.exists():
                assert expected.read_bytes()==source.read_bytes()
            else:
                expected.write_bytes(source.read_bytes())
        storage=heldout_storage
    else:
        performance(tag,storage)
    try:
        with patch.multiple(original,Model=lambda:Adapter(tag),OUT=storage,SOURCES=source_map):
            original.run("candidate",suites)
            original.run("legacy",suites)
        info={"installed":next(item for item in models if item["name"]==tag),
              "residency_after":residency(tag),"think": False if tag.startswith("qwen3:") else None}
        (storage/"model.json").write_text(json.dumps(info,indent=2),encoding="utf-8")
    finally:
        idle(tag)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("tag",choices=TAGS)
    parser.add_argument("--heldout",action="store_true")
    args=parser.parse_args()
    run(args.tag,("heldout216",) if args.heldout else ("fresh216",),args.heldout)

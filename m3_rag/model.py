"""Pinned BGE-M3 dense embeddings through the existing loopback Ollama runtime."""
import json
import math
from urllib.request import ProxyHandler, Request, build_opener

from .corpus import NoRedirect

MODEL = "bge-m3:567m-fp16"
DIGEST = "7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab"
DIMENSIONS = 1024
ENDPOINT = "http://127.0.0.1:11434"


class Embedder:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        self.model = self.find_model()
        if self.model.get("digest") != DIGEST:
            raise RuntimeError(f"{MODEL} digest differs from the M3 lock")

    def get(self, route, payload=None):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        request = Request(ENDPOINT + route, data, {"Content-Type": "application/json"})
        with self.opener.open(request, timeout=120) as response:
            return json.load(response)

    def find_model(self):
        for model in self.get("/api/tags")["models"]:
            if model["name"] == MODEL:
                return model
        raise RuntimeError(f"{MODEL} is missing. Run ollama pull {MODEL}")

    def embed(self, texts):
        response = self.get("/api/embed", {
            "model": MODEL, "input": texts, "truncate": False, "keep_alive": "5m",
        })
        vectors = response.get("embeddings", [])
        if len(vectors) != len(texts):
            raise RuntimeError("Unexpected number of BGE-M3 embeddings")
        for vector in vectors:
            if len(vector) != DIMENSIONS or not all(math.isfinite(value) for value in vector):
                raise RuntimeError("BGE-M3 response contains an invalid vector")
            if not math.isclose(sum(value * value for value in vector), 1.0, abs_tol=0.005):
                raise RuntimeError("Expected unit-normalized BGE-M3 vectors")
        timings = {name: response.get(name) for name in ("total_duration", "load_duration", "prompt_eval_count")}
        return vectors, timings

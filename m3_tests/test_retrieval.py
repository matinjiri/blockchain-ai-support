import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from m3_rag.corpus import cache_path, digest, iter_chunks
from m3_rag.evaluate import score
from m3_rag.model import DIMENSIONS
from m3_rag.store import Retriever, build, index_key


class StubEmbedder:
    def __init__(self):
        self.embedded = 0

    def embed(self, texts):
        self.embedded += len(texts)
        vectors = []
        for text in texts:
            vector = [0.0] * DIMENSIONS
            vector[int("token" in text)] = 1.0
            vectors.append(vector)
        return vectors, {}


def index_process(root, source, operation):
    key = index_key([source])
    path = root / "chroma"
    embedder = StubEmbedder()
    if operation == "build":
        chunks = list(iter_chunks(root, [source]))
        return [build(path, key, chunks, embedder)["embedded"] for _ in range(2)]
    retriever = Retriever(path, key, embedder)
    hits, _ = retriever.query("token", k=5)
    return [(hit["section_id"], hit["text"]) for hit in hits]


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.payload = ("gas " * 200 + "\n" + "token allowance\n").encode()
        self.source = {"id": "test", "sha256": digest(self.payload), "revision": "a" * 40,
                       "title": "Test", "version": "v1", "url": "https://example.test/guide",
                       "repository": "example/test", "path": "guide.md", "language": "en",
                       "sections": [{"id": name, "title": name, "topic": "test", "lines": [line, line]}
                                    for name, line in [("fees", 1), ("erc20", 2)]]}
        cache_path(self.root, self.source).write_bytes(self.payload)

    def test_pinned_input_and_citation(self):
        chunks = list(iter_chunks(self.root, [self.source]))
        self.assertEqual(len(chunks), 3)
        self.assertEqual(chunks[-1].metadata["permalink"],
                         f"https://github.com/example/test/blob/{'a' * 40}/guide.md#L2-L2")
        self.assertEqual(chunks, list(iter_chunks(self.root, [self.source])))
        cache_path(self.root, self.source).write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            list(iter_chunks(self.root, [self.source]))

    def test_reuses_index_and_ranks_distinct_sections(self):
        # A fresh reader must reopen the persisted index. Process exit also releases Windows HNSW locks.
        script = ("import json,sys; from pathlib import Path; "
                  "from m3_tests.test_retrieval import index_process; "
                  "print(json.dumps(index_process(Path(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3])))")

        def run(operation):
            process = subprocess.run([sys.executable, "-B", "-c", script, str(self.root),
                                      json.dumps(self.source), operation], capture_output=True,
                                     text=True, timeout=30)
            self.assertEqual(process.returncode, 0, process.stderr)
            return json.loads(process.stdout)

        self.assertEqual(run("build"), [3, 0])
        hits = run("query")
        self.assertEqual([section for section, _ in hits], ["test/erc20", "test/fees"])
        self.assertEqual(hits[0][1], "token allowance")

    def test_scores_distinct_gold_coverage_and_rank(self):
        metrics = score(["a", "b", "c"], ["b", "c"])
        self.assertEqual(metrics["recall"]["1"], 0)
        self.assertEqual(metrics["recall"]["3"], 1)
        self.assertEqual(metrics["rr_at_10"], 0.5)
        self.assertEqual(score(["a"], ["b"])["rr_at_10"], 0)


if __name__ == "__main__":
    unittest.main()

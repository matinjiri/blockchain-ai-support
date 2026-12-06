"""Load exact upstream sources and build a deterministic citation corpus."""
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import HTTPRedirectHandler, Request, build_opener

MANIFEST = Path(__file__).with_name("sources.json")
CHUNK_POLICY = "lines-v1-160w-24overlap"
WINDOW = 160
OVERLAP = 24
MAX_SOURCE = 2_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    metadata: dict

    @property
    def embedding_text(self):
        return f"{self.metadata['title']} > {self.metadata['section_title']}\n\n{self.text}"


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def manifest():
    return json.loads(MANIFEST.read_bytes())


def raw_url(source):
    return f"https://raw.githubusercontent.com/{source['repository']}/{source['revision']}/{source['path']}"


def cache_path(directory, source):
    return directory / f"{source['id']}-{source['sha256'][:16]}.txt"


def verify_bytes(payload, source):
    actual = digest(payload)
    if actual != source["sha256"]:
        raise ValueError(f"{source['id']}: source SHA-256 mismatch: {actual}")
    return payload


def fetch_source(directory, source):
    directory.mkdir(parents=True, exist_ok=True)
    file = cache_path(directory, source)
    if file.exists():
        verify_bytes(file.read_bytes(), source)
        return
    request = Request(raw_url(source), headers={"User-Agent": "blockchain-ai-support/m3"})
    with build_opener(NoRedirect()).open(request, timeout=30) as reply:
        content = reply.read(MAX_SOURCE + 1)
    if len(content) > MAX_SOURCE:
        raise ValueError(f"{source['id']}: source exceeded {MAX_SOURCE} bytes")
    verify_bytes(content, source)
    with NamedTemporaryFile(dir=directory, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(content)
    try:
        temp.replace(file)
    finally:
        temp.unlink(missing_ok=True)


def fetch_all(directory, sources):
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda source: fetch_source(directory, source), sources))


MARKDOWN_LINK = re.compile(r"!?\[([^\]]+)\]\([^)]*\)")
RST_LINK = re.compile(r"`([^<`]+)\s*<[^>]+>`_+")
RST_ROLE = re.compile(r":[\w-]+:`([^`]+)`")
HTML_TAG = re.compile(r"</?[A-Za-z][^>]*>")
DECORATION = re.compile(r"^[\s=*_\-|:~.]+$")


def clean(line):
    line = line.strip()
    if DECORATION.fullmatch(line) or line.startswith((".. ", "```", "~~~", "// SPDX")):
        return ""
    line = re.sub(r"^\*\s*(@(?:dev|notice)\s+)?", "", line)
    line = MARKDOWN_LINK.sub(r"\1", line)
    line = RST_LINK.sub(r"\1", line)
    line = RST_ROLE.sub(r"\1", line)
    line = HTML_TAG.sub("", line)
    line = re.sub(r"\s*\{#[^}]+\}", "", line)
    return line.replace("`", "").replace("**", "").strip()


def iter_chunks(directory, sources):
    seen = set()
    for source in sources:
        payload = verify_bytes(cache_path(directory, source).read_bytes(), source)
        lines = payload.decode("utf-8").splitlines()
        for section in source["sections"]:
            section_id = f"{source['id']}/{section['id']}"
            if section_id in seen:
                raise ValueError(f"Duplicate section: {section_id}")
            seen.add(section_id)
            first, last = section["lines"]
            if not 1 <= first <= last <= len(lines):
                raise ValueError(f"Invalid source line span: {section_id}")
            words = [(word, line_number)
                     for line_number in range(first, last + 1)
                     for word in clean(lines[line_number - 1]).split()]
            if not words:
                raise ValueError(f"No source text in section: {section_id}")
            for start in range(0, len(words), WINDOW - OVERLAP):
                part = words[start:start + WINDOW]
                text = " ".join(word for word, _ in part)
                line_from, line_to = part[0][1], part[-1][1]
                fragment = section.get("anchor")
                metadata = {
                    "source_id": source["id"], "source_url": source["url"],
                    "section_url": f"{source['url']}#{fragment}" if fragment else source["url"],
                    "version": source["version"], "revision": source["revision"],
                    "source_sha256": source["sha256"], "title": source["title"],
                    "section_id": section_id, "section_title": section["title"], "topic": section["topic"],
                    "language": source["language"], "line_start": line_from, "line_end": line_to,
                    "permalink": (f"https://github.com/{source['repository']}/blob/{source['revision']}/"
                                  f"{source['path']}#L{line_from}-L{line_to}"),
                }
                id_input = "\n".join((section_id, source["revision"], str(start), text)).encode()
                yield Chunk(digest(id_input)[:32], text, metadata)
                if start + WINDOW >= len(words):
                    break

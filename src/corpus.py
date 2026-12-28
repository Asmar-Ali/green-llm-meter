"""Download the EU AI Act, split it into citeable chunks, and embed them.

    uv run python src/corpus.py download   # no API key needed
    uv run python src/corpus.py split      # no API key needed
    uv run python src/corpus.py embed      # local model, downloads about 220 MB once
"""

import argparse
import copy
import datetime as dt
import hashlib
import json
import re
import urllib.request

import numpy as np
from bs4 import BeautifulSoup, NavigableString, Tag

import config

RAW_DIR = config.CORPUS_DIR / "raw"
MANIFEST = config.CORPUS_DIR / "sources.json"
CHUNKS = config.CORPUS_DIR / "chunks.jsonl"
EMBEDDINGS = config.CORPUS_DIR / "embeddings.npz"

BLOCK_TAGS = {"div", "p", "table", "tbody", "tr", "td", "ul", "ol", "li", "hr", "br", "col"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download() -> None:
    """Fetch each source once. A file that no longer matches its recorded hash is an error."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for key, source in config.SOURCES.items():
        path = RAW_DIR / source["file"]
        url = f"https://publications.europa.eu/resource/celex/{source['celex']}"
        if not path.exists():
            request = urllib.request.Request(
                url, headers={"Accept": "application/xhtml+xml", "Accept-Language": "eng"}
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                path.write_bytes(response.read())
        digest = sha256(path.read_bytes())
        recorded = manifest.get(key)
        if recorded and recorded["sha256"] != digest:
            raise SystemExit(f"{path.name} does not match the hash in {MANIFEST.name}")
        if not recorded:
            manifest[key] = {
                "celex": source["celex"],
                "url": url,
                "sha256": digest,
                "downloaded": dt.date.today().isoformat(),
                "attribution": "Source: EUR-Lex, © European Union",
            }
        print(f"{source['file']}  {digest}")
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")


# --- XHTML to plain text -------------------------------------------------------------------


def load(file_name: str) -> BeautifulSoup:
    soup = BeautifulSoup((RAW_DIR / file_name).read_bytes(), "lxml-xml")
    # Amendment markers and footnote bodies are not part of the law's wording.
    for tag in soup.find_all("p", class_=["modref", "arrow", "footnote"]):
        tag.decompose()
    # Footnote references: internal links that wrap a superscript.
    for link in soup.find_all("a", href=re.compile("^#")):
        if link.find("span", class_=re.compile("super")):
            link.decompose()
    # Remaining superscripts are meaningful, e.g. 10^25 floating point operations.
    for span in soup.find_all("span", class_=["superscript", "oj-super"]):
        span.insert(0, "^")
    return soup


def clean(text: str) -> str:
    text = re.sub(r"[►▼]\s*[A-Z]\d*", "", text).replace("◄", "")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*\(\s*\)", "", text)  # parentheses left around a removed footnote mark
    text = re.sub(r"\s+([,;:.])", r"\1", text)
    return text.strip()


def prefix(marker: str, lines: list[str]) -> list[str]:
    """Put a list marker or paragraph number on the same line as the text it introduces."""
    marker = clean(marker)
    if not marker:
        return lines
    if not lines:
        return [marker]
    return [f"{marker} {lines[0]}", *lines[1:]]


def to_lines(element: Tag) -> list[str]:
    classes = element.get("class", "").split()

    if "grid-container" in classes:
        columns = element.find_all("div", recursive=False)
        if len(columns) == 2:
            return prefix(columns[0].get_text(), to_lines(columns[1]))

    if element.name == "table":
        out: list[str] = []
        for row in element.find_all("tr"):
            if row.find_parent("table") is not element:
                continue
            cells = [to_lines(cell) for cell in row.find_all("td", recursive=False)]
            cells = [cell for cell in cells if cell]
            if len(cells) == 2 and len(cells[0]) == 1 and len(cells[0][0]) <= 8:
                out += prefix(cells[0][0], cells[1])
            elif cells:
                out.append(" | ".join(" ".join(cell) for cell in cells))
        return out

    out, buffer, number = [], [], ""

    def flush() -> None:
        text = clean("".join(buffer))
        buffer.clear()
        if text:
            out.append(text)

    for child in element.children:
        if isinstance(child, NavigableString):
            buffer.append(str(child))
        elif "no-parag" in child.get("class", ""):
            number = child.get_text()
        elif child.name in BLOCK_TAGS:
            flush()
            out += to_lines(child)
        elif child.find(list(BLOCK_TAGS)):
            flush()
            out += to_lines(child)
        else:
            buffer.append(child.get_text())
    flush()
    return prefix(number, out)


# --- Chunking ------------------------------------------------------------------------------


NUMBERED = re.compile(r"\d+[a-z]*\.(\d+\.?)*\s")  # "3. ", "6a. ", "3.1. "
POINT = re.compile(r"\(\w+\)\s")  # "(a) ", "(12) "
SECTION = re.compile(r"Section \w+\b")


def count_words(lines: list[str]) -> int:
    return sum(len(line.split()) for line in lines)


def group_section(paragraphs: list[list[str]]) -> list[list[str]]:
    """One group per numbered paragraph or, where there are none, per lettered point.

    A short introduction is repeated in every group, because a point such as
    "(c) 2 December 2027 as regards ..." means little without it.
    """
    firsts = [paragraph[0] for paragraph in paragraphs]
    marker = NUMBERED if any(NUMBERED.match(first) for first in firsts) else POINT
    intro: list[str] = []
    groups: list[list[str]] = []
    for paragraph in paragraphs:
        if marker.match(paragraph[0]):
            groups.append(list(paragraph))
        elif groups:
            groups[-1] += paragraph
        else:
            intro += paragraph
    if not groups:
        return [intro]
    if not intro:
        return groups
    if count_words(intro) <= config.MAX_REPEATED_WORDS:
        return [intro + group for group in groups]
    return [intro, *groups]


def group_paragraphs(paragraphs: list[list[str]]) -> list[list[str]]:
    sections: list[list[list[str]]] = [[]]
    for paragraph in paragraphs:
        if SECTION.match(paragraph[0]) and sections[-1]:
            sections.append([])
        sections[-1].append(paragraph)
    return [group for section in sections for group in group_section(section)]


def split_long(lines: list[str], max_words: int) -> list[list[str]]:
    """Split at line breaks, and inside a line only at sentence ends.

    A short opening line is repeated in each piece so that its points keep their context.
    """
    if count_words(lines) <= max_words:
        return [lines]
    units: list[str] = []
    for line in lines:
        long = len(line.split()) > max_words
        units += re.split(r"(?<=[.;]) (?=[A-Z])", line) if long else [line]
    has_lead = len(lines) > 1 and len(lines[0].split()) <= config.MAX_REPEATED_WORDS
    lead = [lines[0]] if has_lead else []

    pieces, current = [], []
    for unit in units:
        if len(current) > len(lead) and count_words([*current, unit]) > max_words:
            pieces.append(current)
            current = list(lead)
        current.append(unit)
    pieces.append(current)
    return pieces


def make_chunks(doc_id: str, label: str, title: str, paragraphs: list[list[str]]) -> list[dict]:
    parts = [
        piece
        for group in group_paragraphs(paragraphs)
        for piece in split_long(group, config.MAX_CHUNK_WORDS)
    ]
    heading = f"{label}: {title}" if title else label
    return [
        {
            "id": doc_id if len(parts) == 1 else f"{doc_id}#{index}",
            "label": label,
            "title": title,
            "text": "\n".join([heading, *lines]),
        }
        for index, lines in enumerate(parts, start=1)
    ]


def split_titled(division: Tag, label: str, heading_classes: set[str]) -> tuple[str, list]:
    """Separate a division's title from its paragraphs."""
    title, paragraphs = "", []
    for child in division.find_all(recursive=False):
        classes = set(child.get("class", "").split())
        if classes & heading_classes:
            text = clean(child.get_text())
            if text.lower() != label.lower():
                title = text
            continue
        holder = BeautifulSoup("<div/>", "lxml-xml").div
        holder.append(copy.copy(child))
        lines = to_lines(holder)
        if lines:
            paragraphs.append(lines)
    return title, paragraphs


def build_chunks() -> list[dict]:
    chunks: list[dict] = []

    original = load(config.SOURCES["original"]["file"])
    for division in original.find_all("div", id=re.compile(r"^rct_\d+$")):
        number = division["id"].split("_")[1]
        lines = to_lines(division)
        lines[0] = lines[0].removeprefix(f"({number})").strip()
        chunks += make_chunks(division["id"], f"Recital {number}", "", [lines])

    consolidated = load(config.SOURCES["consolidated"]["file"])
    for division in consolidated.find_all("div", id=re.compile(r"^art_\d+[a-z]?$")):
        label = f"Article {division['id'].split('_')[1]}"
        title, paragraphs = split_titled(division, label, {"title-article-norm", "eli-title"})
        chunks += make_chunks(division["id"], label, title, paragraphs)

    for division in consolidated.find_all("div", id=re.compile(r"^anx_[IVX]+$")):
        label = f"Annex {division['id'].split('_')[1]}"
        title, paragraphs = split_titled(division, label, {"title-annex-1", "title-annex-2"})
        chunks += make_chunks(division["id"], label, title, paragraphs)

    return chunks


def split() -> None:
    chunks = build_chunks()
    with CHUNKS.open("w", encoding="utf-8") as handle:
        for chunk in chunks:
            handle.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    words = sorted(len(chunk["text"].split()) for chunk in chunks)
    documents = {chunk["id"].split("#")[0] for chunk in chunks}
    for kind in ("rct", "art", "anx"):
        print(f"{kind}: {sum(d.startswith(kind) for d in documents)} documents")
    print(f"{len(chunks)} chunks, words min/median/max {words[0]}/{words[len(words) // 2]}/{words[-1]}")


def load_chunks() -> list[dict]:
    with CHUNKS.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle]


def embed_texts(texts: list[str], kind: str) -> np.ndarray:
    """Unit-length vectors, so a dot product is the cosine similarity.

    Runs on this machine, so EcoLogits does not meter it. kind is "search_document" or
    "search_query"; it selects the prefix the model expects.
    """
    from fastembed import TextEmbedding

    model = TextEmbedding(config.EMBEDDING_MODEL, cache_dir=str(config.EMBEDDING_CACHE))
    prefixed = [config.EMBEDDING_PREFIXES[kind] + text for text in texts]
    # The model would silently cut off anything beyond its limit.
    tokenizer = copy.deepcopy(model.model.tokenizer)
    limit = tokenizer.truncation["max_length"]
    tokenizer.no_truncation()
    too_long = [text[:60] for text in prefixed if len(tokenizer.encode(text).ids) > limit]
    if too_long:
        raise SystemExit(f"{len(too_long)} texts exceed {limit} tokens, e.g. {too_long[0]!r}")
    # One at a time: with some models a vector shifts with the other texts in its batch.
    matrix = np.array(list(model.embed(prefixed, batch_size=1)), dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def embed() -> None:
    chunks = load_chunks()
    vectors = embed_texts([chunk["text"] for chunk in chunks], "search_document")
    np.savez(
        EMBEDDINGS,
        vectors=vectors,
        ids=np.array([chunk["id"] for chunk in chunks]),
        model=np.array(config.EMBEDDING_MODEL),
        chunks_sha256=np.array(sha256(CHUNKS.read_bytes())),
    )
    print(f"{vectors.shape[0]} vectors of size {vectors.shape[1]} saved to {EMBEDDINGS.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["download", "split", "embed"])
    {"download": download, "split": split, "embed": embed}[parser.parse_args().command]()

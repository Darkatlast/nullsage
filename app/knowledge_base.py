import io
import math
import os
import re
import textwrap
from collections import Counter
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

PROJECT = Path(__file__).resolve().parent.parent
MODEL_DIR = PROJECT / "data" / "models" / "all-MiniLM-L6-v2"


class LocalEmbedder(ONNXMiniLM_L6_V2):
    """all-MiniLM-L6-v2 on ONNX Runtime, stored inside the project folder."""
    DOWNLOAD_PATH = MODEL_DIR


def embed(texts: list) -> list:
    if not (MODEL_DIR / "onnx" / "model.onnx").exists():
        # Without this check chromadb would try to download the model by itself.
        raise RuntimeError("Search model missing. Run once with internet: python app/setup_offline.py")
    return [vector.tolist() for vector in embedder(texts)]


# 1. Persistent ChromaDB client and embedding model
client = chromadb.PersistentClient(path=str(PROJECT / "data" / "rag_storage"))
embedder = LocalEmbedder(preferred_providers=["CPUExecutionProvider"])

collection = client.get_or_create_collection(
    name="documents",
    metadata={"hnsw:space": "cosine"}
)

SUPPORTED_EXTENSIONS = (".txt", ".md", ".pdf", ".html", ".htm")

def extract_text(filename: str, content: bytes) -> str:
    """Turn an uploaded/loaded file into plain text. Raises ValueError for unsupported types."""
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        pages = (page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)
        return "\n".join(pages)
    if name.endswith((".html", ".htm")):
        return html_to_text(content.decode("utf-8", errors="ignore"))
    if name.endswith((".txt", ".md")):
        return content.decode("utf-8", errors="ignore")
    raise ValueError(f"Unsupported file type: {filename} (use {', '.join(SUPPORTED_EXTENSIONS)})")

def html_to_text(raw_html: str) -> str:
    """Convert a page to Markdown-like text: '#' headings and fenced code blocks."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup
    code_blocks = []
    for pre in main.find_all("pre"):
        code_blocks.append(pre.get_text().strip("\n"))
        pre.replace_with(f"\n@@CODE{len(code_blocks) - 1}@@\n")
    for level in range(1, 7):
        for heading in main.find_all(f"h{level}"):
            heading.replace_with(f"\n{'#' * level} {heading.get_text(' ', strip=True)}\n")
    for tag in main.find_all(["p", "div", "li", "tr", "br", "section", "ul", "ol", "table"]):
        tag.insert_before("\n")
        tag.insert_after("\n")
    lines = (re.sub(r"\s+", " ", line).strip() for line in main.get_text().splitlines())
    text = "\n".join(line for line in lines if line)
    return re.sub(r"@@CODE(\d+)@@", lambda m: f"```\n{code_blocks[int(m.group(1))]}\n```", text)

def _split_long(block: str, max_chars: int) -> list:
    """Split one oversized block at line ends (or between words if a single line is too long)."""
    is_code = block.startswith("```")
    lines = []
    for line in block.splitlines():
        if is_code and line.startswith("```"):
            continue
        lines += [line] if len(line) <= max_chars else textwrap.wrap(line, max_chars)
    parts = _pack(lines, max_chars)
    return [f"```\n{p}\n```" for p in parts] if is_code else parts

def _pack(pieces: list, max_chars: int) -> list:
    """Join neighbouring pieces with line breaks, up to max_chars each."""
    packed, current = [], ""
    for piece in pieces:
        if current and len(current) + len(piece) > max_chars:
            packed.append(current)
            current = piece
        else:
            current = f"{current}\n{piece}" if current else piece
    if current.strip():
        packed.append(current)
    return packed

def chunk_text(text: str, max_chars: int = 800) -> list:
    """Split at headings and paragraphs. Line breaks and code blocks are kept, and
    each chunk starts with its heading so it still makes sense on its own.
    The search model reads 256 tokens at most, which is roughly 800 characters."""
    sections, heading, blocks, buffer, in_code = [], "", [], [], False

    def end_block():
        if any(line.strip() for line in buffer):
            blocks.append("\n".join(buffer).strip("\n"))
        buffer.clear()

    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            if not in_code:
                end_block()
            buffer.append(line.strip())
            if in_code:
                end_block()
            in_code = not in_code
        elif in_code:
            buffer.append(line)
        elif re.match(r"#{1,6}\s", line):
            end_block()
            sections.append((heading, blocks))
            heading, blocks = line.strip(), []
        elif not line.strip():
            end_block()
        else:
            buffer.append(line)
    if in_code:
        buffer.append("```")
    end_block()
    sections.append((heading, blocks))

    chunks = []
    for heading, blocks in sections:
        pieces = []
        for block in blocks:
            pieces += [block] if len(block) <= max_chars else _split_long(block, max_chars)
        chunks += [f"{heading}\n{body}".strip() for body in _pack(pieces, max_chars)]
    return chunks

def ingest_raw_text(text: str, source_name: str):
    """Chunks and embeds raw string content into ChromaDB."""
    clean_text = text.strip()
    if not clean_text:
        return 0

    chunks = chunk_text(clean_text)
    if not chunks:
        return 0
    embeddings = embed(chunks)
    ids = [f"{source_name}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [{"source": source_name} for _ in chunks]

    # Drop chunks from an earlier upload of the same file, otherwise a shorter
    # new version leaves stale chunks behind.
    collection.delete(where={"source": source_name})
    collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )
    return len(chunks)

def list_documents() -> dict:
    """Name of each loaded document and its number of chunks."""
    metas = collection.get(include=["metadatas"])["metadatas"]
    return dict(sorted(Counter(m.get("source", "unknown") for m in metas).items()))

def read_document(source: str) -> str:
    """The stored text of one document, or "" when it is not loaded."""
    found = collection.get(where={"source": source}, include=["documents"])
    in_order = sorted(zip(found["ids"], found["documents"]), key=lambda c: int(c[0].rsplit("_", 1)[1]))
    return "\n\n".join(text for _, text in in_order)

def delete_document(source: str) -> bool:
    """Remove one document from the database. The original file is not touched."""
    ids = collection.get(where={"source": source}, include=[])["ids"]
    if ids:
        collection.delete(ids=ids)
    return bool(ids)

# ---------------------------------------------------------------- search
MEANING_CUTOFF = 0.55   # cosine distance that is a match by itself (lower = stricter)
KEYWORD_CUTOFF = 0.80   # allowed distance when the question's own words are in the chunk
MIN_KEYWORD_SHARE = 0.4 # share of the question's important words the chunk must contain
RARE_WORD_CUTOFF = 0.92 # allowed distance when the chunk contains all of them (e.g. just "bloodhound")

_STOPWORDS = set("""
a about again all also am an and another any are as at be been but by can cool could did detail do doe down example explain first for from get give
go great had has have help how i if in into is it its just kind know learn let like list make me more most
my need of on one or ok okay our please said second see show should so some something tell than thanks that thats the their them
then there these they thing things thi those to too tool unique up us use used using want wa way we were what
what when where which who why will with work works would write you your today now
aur ap aap bata batao btao chahiye hai hain ho hota hoti hote hum ka kaise kese karna karne karo karta
karte karti kar ke ki kia kis kon kaun ko kya kyun liye main mein me mujhe na nahi par per rokein se si
sakta sakte sakti tak tha thi tum wo woh ya ye yeh
""".split())

def _words(text: str, parts: bool = False) -> set:
    """Lower-case words without plural 's'. "Wi-Fi" becomes "wifi", plus "wi" and "fi" with parts=True."""
    words = set()
    for word in re.findall(r"[a-z0-9\u0600-\u06ff]+(?:[-.][a-z0-9]+)*", text.lower()):
        words.add(re.sub(r"[-.]", "", word))
        if parts:
            words.update(re.split(r"[-.]", word))
    return {w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words}

def keyword_share(question: str, chunks: list) -> list:
    """For each chunk, the share (0 to 1) of the question's important words it contains.
    Rare words such as tool names count more than common ones."""
    wanted = {w for w in _words(question) - _STOPWORDS if len(w) > 1}
    if not wanted:
        return [0.0] * len(chunks)
    chunk_words = [_words(c, parts=True) for c in chunks]
    found_in = Counter(w for words in chunk_words for w in wanted & words)
    weight = {w: math.log(1 + len(chunks) / (1 + found_in[w])) for w in wanted}
    total = sum(weight.values())
    return [sum(weight[w] for w in wanted & words) / total for words in chunk_words]

def query_knowledge(query_text: str, max_chunks: int = 2, skip: str = ""):
    """Return (reference text, list of sources). Both are empty when nothing matches.
    Sources whose name contains skip are left out."""
    stored = collection.get(include=["documents", "metadatas"])
    if not stored["ids"]:
        return "", []
    found = collection.query(query_embeddings=embed([query_text]), n_results=len(stored["ids"]), include=["distances"])
    distance = dict(zip(found["ids"][0], found["distances"][0]))
    shares = keyword_share(query_text, stored["documents"])

    matches = []
    for id_, doc, meta, share in zip(stored["ids"], stored["documents"], stored["metadatas"], shares):
        if skip and skip in meta.get("source", ""):
            continue
        dist = distance.get(id_, 1.0)
        if (dist <= MEANING_CUTOFF
                or (share >= MIN_KEYWORD_SHARE and dist <= KEYWORD_CUTOFF)
                or (share > 0.99 and dist <= RARE_WORD_CUTOFF)):
            matches.append((dist - 0.3 * share, doc, meta.get("source", "unknown")))
    matches.sort(key=lambda m: m[0])

    best = matches[:max_chunks]
    text = "\n\n".join(f"[Source: {source}]\n{doc}" for _, doc, source in best)
    return text, list(dict.fromkeys(source for _, _, source in best))

"""
kali_ai.py: the assistant in the terminal. Works offline, and never runs the commands it suggests.

    kali-ai                                        start a chat
    kali-ai "how do I scan all ports with nmap?"   ask one question
    nmap -sV 10.10.10.5 | kali-ai "explain this"   explain a tool's output
    kali-ai --add notes.pdf                        add documents (.txt .md .pdf .html)
    kali-ai --list                                 show loaded documents

If the web version is running, its loaded model is used. Otherwise the model is loaded here.
"""

import argparse
import contextlib
import json
import os
import re
import sys

import httpx

PROJECT = os.path.dirname(os.path.abspath(__file__))
SERVER = "http://127.0.0.1:8000"


class ServerBackend:
    """Uses the running web version, so the model is not loaded twice."""

    def __init__(self, http):
        self.http = http

    def answer(self, history):
        with self.http.stream("POST", "/chat", json={"messages": history}) as reply:
            reply.raise_for_status()
            for line in reply.iter_lines():
                if line.startswith("data: "):
                    yield json.loads(line[6:])

    def add(self, name, content):
        reply = self.http.post("/upload", files={"file": (name, content)})
        reply.raise_for_status()
        result = reply.json()
        return result["status"] == "success", result["message"]

    def documents(self):
        return self.http.get("/documents").raise_for_status().json()


class LocalBackend:
    """Loads the documents, and the model when it is needed, in this process."""

    def __init__(self):
        os.chdir(PROJECT)  # the model and database paths are relative to the project

    def load_model(self):
        print("Loading the model...", file=sys.stderr)
        with contextlib.redirect_stdout(sys.stderr):
            import assistant
            import llm_backend
            if not llm_backend.is_loaded():
                llm_backend.load()
        return assistant

    def answer(self, history):
        import llm_backend
        assistant = sys.modules.get("assistant") if llm_backend.is_loaded() else self.load_model()
        yield from assistant.answer(history)

    def add(self, name, content):
        import knowledge_base as kb
        try:
            count = kb.ingest_raw_text(kb.extract_text(name, content), name)
        except Exception as e:
            return False, f"Could not add '{name}': {e}"
        return count > 0, f"Added '{name}' ({count} chunks)." if count else f"'{name}' has no readable text."

    def documents(self):
        import knowledge_base as kb
        return kb.list_documents()


def connect():
    # trust_env=False: ignore proxy settings (e.g. Burp), this never leaves the computer.
    http = httpx.Client(base_url=SERVER, trust_env=False, timeout=httpx.Timeout(None, connect=2))
    try:
        if "model" in http.get("/model", timeout=3).json():
            return ServerBackend(http)
    except (httpx.HTTPError, ValueError, TypeError):
        pass
    http.close()
    return LocalBackend()


def show_answer(backend, history):
    """Print the answer while it is written. Returns the text; Ctrl+C stops it."""
    text = ""
    events = backend.answer(history)
    try:
        for event in events:
            if event.get("meta"):
                dim, reset = ("\033[2m", "\033[0m") if sys.stdout.isatty() else ("", "")
                print(f"{dim}{_printable(event['meta'])}{reset}\n", flush=True)
            if event.get("text"):
                text += event["text"]
                print(_printable(event["text"]), end="", flush=True)
    except KeyboardInterrupt:
        print(" [stopped]", end="")
    finally:
        events.close()
    print()
    return text


def _printable(text):
    """Remove control characters, so scanned hosts cannot send commands to the terminal."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)


def chat(backend):
    with contextlib.suppress(ImportError):
        import readline  # noqa: F401  (arrow keys and history in input())
    if isinstance(backend, LocalBackend):
        backend.load_model().warm_up()
    print("Ask a question. /new starts a new chat, Ctrl+C stops an answer, Ctrl+D exits.")
    history = []
    while True:
        try:
            question = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question in ("/exit", "/quit", "exit", "quit"):
            return
        if question == "/new":
            history = []
            print("New chat.")
        elif question:
            history.append({"role": "user", "content": question})
            print()
            text = show_answer(backend, history)
            if text:
                history.append({"role": "assistant", "content": text})
            else:
                history.pop()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="kali-ai", description=__doc__.split("\n\n    ")[0].strip(),
                                     epilog='Example: nmap -sV 10.10.10.5 | kali-ai "explain this"')
    parser.add_argument("question", nargs="*", help="leave empty to start a chat")
    parser.add_argument("--add", nargs="+", metavar="FILE", help="add documents (.txt .md .pdf .html)")
    parser.add_argument("--list", action="store_true", help="show loaded documents")
    args = parser.parse_args(argv)
    question = " ".join(args.question).strip()

    if args.add or args.list:
        files = []
        for path in args.add or []:  # read first: LocalBackend changes the folder
            try:
                with open(path, "rb") as f:
                    files.append((os.path.basename(path), f.read()))
            except OSError as e:
                print(f"Cannot read {path}: {e.strerror}", file=sys.stderr)
        ok = len(files) == len(args.add or [])
        backend = connect()
        for name, content in files:
            added, message = backend.add(name, content)
            print(message)
            ok = ok and added
        if args.list:
            for name, chunks in backend.documents().items():
                print(f"{chunks:5d} chunks  {_printable(name)}")
        return 0 if ok else 1

    piped = "" if sys.stdin.isatty() else sys.stdin.buffer.read().decode("utf-8", errors="replace").strip()
    if piped and (question or "\n" in piped):
        question = f"{question or 'Explain this output.'}\n```\n{piped}\n```"
    question = question or piped

    if question:
        return 0 if show_answer(connect(), [{"role": "user", "content": question}]) else 1
    if not sys.stdin.isatty():
        print("Nothing to explain: the piped output is empty.", file=sys.stderr)
        return 1
    chat(connect())
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except httpx.HTTPError as e:
        sys.exit(f"The web version stopped answering: {e}")
    except KeyboardInterrupt:
        sys.exit(130)

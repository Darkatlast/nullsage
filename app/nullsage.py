"""
nullsage.py: the assistant in the terminal. Works offline, and never runs the commands it suggests.

    nullsage                                        start a chat
    nullsage "how do I scan all ports with nmap?"   ask one question
    nmap -sV 10.10.10.5 | nullsage "explain this"   explain a tool's output
    nullsage /nmap                                  show a tool's cheat sheet
    nullsage --add notes.pdf                        add documents (.txt .md .pdf .html)
    nullsage --list                                 show loaded documents

If the web version is running, its loaded model is used. Otherwise the model is loaded here.
"""

import argparse
import contextlib
import glob
import io
import json
import os
import re
import sys
from difflib import get_close_matches

import httpx

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START_FOLDER = os.getcwd()
os.chdir(PROJECT)  # before the other imports: the model and database paths are relative to the project

import skills
import terminal

SERVER = "http://127.0.0.1:8000"
COMMANDS = {
    "/help": "Show these commands",
    "/skills": "List the tool cheat sheets",
    "/docs": "List the loaded documents",
    "/add": "Add a document: /add notes.pdf",
    "/back": "Leave the current skill",
    "/new": "Start a new chat",
    "/exit": "Close the assistant",
}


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

    def model(self):
        return self.http.get("/model").raise_for_status().json()["model"]

    def add(self, name, content):
        reply = self.http.post("/upload", files={"file": (name, content)})
        reply.raise_for_status()
        result = reply.json()
        return result["status"] == "success", result["message"]

    def documents(self):
        return self.http.get("/documents").raise_for_status().json()


class LocalBackend:
    """Loads the documents, and the model when it is needed, in this process."""

    def load_model(self):
        in_chat = sys.stdin.isatty() and sys.stdout.isatty()
        details = io.StringIO() if in_chat else sys.stderr  # keep the start screen clean
        with terminal.waiting("Loading the model...", stderr=True), contextlib.redirect_stdout(details):
            import assistant
            import llm_backend
            if not llm_backend.is_loaded():
                llm_backend.load()
                if in_chat:
                    assistant.warm_up()
        return assistant

    def model(self):
        self.load_model()
        import llm_backend
        return llm_backend.get_model_name()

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


def show_skill(message: str) -> bool:
    """Handle what needs no AI model: /skills, a cheat sheet, or a mistyped skill. False when it is a question."""
    if message.lower() == "/skills":
        terminal.show_table("Skills", [(f"/{s.name}", s.description, s.group) for s in skills.grouped()],
                            "`/nmap` shows a cheat sheet. `/nmap your question` asks the AI about it.")
        return True
    name, question = skills.split_command(message)
    if name and not question:
        terminal.show_text(skills.sheet(name))
        return True
    word = re.match(r"/([\w-]+)(\s|$)", message)
    if name or not word:
        return False
    meant = skills.similar(word[1]) or "".join(get_close_matches(word[1], [c[1:] for c in COMMANDS], n=1, cutoff=0.7))
    if meant or word[0] == message:
        terminal.notice(f"There is no `/{word[1]}`. " + (f"Did you mean `/{meant}`?" if meant else "Type `/skills` for the list."), "bold")
        return True
    return False


def read_file(path: str):
    """(name, content) of a file. Paths count from the folder where nullsage was started."""
    with open(os.path.join(START_FOLDER, os.path.expanduser(path)), "rb") as f:
        return os.path.basename(path), f.read()


def _matching_files(start: str) -> list:
    paths = glob.glob(os.path.join(START_FOLDER, os.path.expanduser(glob.escape(start))) + "*")
    typed = os.path.dirname(start)
    return [os.path.join(typed, os.path.basename(p)) + ("/" if os.path.isdir(p) else "") for p in sorted(paths)]


def _document_row(name: str, parts: int):
    """Web pages: the last part of the address, with the site next to it."""
    size = "1 part" if parts == 1 else f"{parts} parts"
    web = re.match(r"https?://([^/]+).*?([^/]+)/*$", name)
    return (web[2], f"{size}, {web[1]}") if web else (name, size)


def chat(backend):
    terminal.clear_screen()
    model = backend.model()
    known = skills.all_skills()
    commands = [(name, text, []) for name, text in COMMANDS.items()]
    commands[2:2] = [(f"/{s.name}", s.description, [f"/{a}" for a in s.aliases]) for s in known.values()]
    user_input = terminal.Input(commands, _matching_files)
    terminal.show_banner(model, len(backend.documents()), len(known))
    history, skill = [], ""
    while True:
        try:
            question = user_input.ask(skill)
        except KeyboardInterrupt:  # clears the line, like in a shell
            continue
        except EOFError:
            print()
            return
        begun = [name for name, _, _ in commands if name.startswith(question.lower())]
        if question.startswith("/") and len(begun) == 1:  # "/nm" is enough for /nmap
            question = begun[0]
        command, _, rest = question.partition(" ")
        command = command.lower()
        if not question:
            continue
        print()
        if question.lower() in ("/exit", "/quit", "exit", "quit"):
            return
        if question in ("/", "/help"):
            terminal.show_table("Commands", list(COMMANDS.items()),
                                "Ctrl+C stops an answer. Ctrl+D closes the assistant. Start a question with a skill, "
                                "for example `/nmap how do I scan all ports?`")
        elif question == "/new":
            history, skill = [], ""
            terminal.notice("New chat.")
        elif question == "/back":
            skill = ""
            terminal.notice("Back to general questions.")
        elif question == "/docs":
            terminal.show_table("Documents", [_document_row(*entry) for entry in backend.documents().items()])
        elif command == "/add":
            try:
                terminal.notice(backend.add(*read_file(rest.strip().strip("\"'")))[1] if rest.strip() else "Write the file name after it: `/add notes.pdf`")
            except OSError as e:
                terminal.notice(f"Cannot read {rest.strip()}: {e.strerror}", "bold")
        elif show_skill(question):
            opened = skills.split_command(question)[0]
            if opened:
                skill = opened
                terminal.notice(f"\nYour next questions are about {skill}. `/back` leaves it.")
        else:
            if skill and not skills.split_command(question)[0]:
                question = f"/{skill} {question}"
            history.append({"role": "user", "content": question})
            text = terminal.show_answer(backend.answer(history))
            if text:
                history.append({"role": "assistant", "content": text})
            else:
                history.pop()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="nullsage", description="An offline security assistant. It never runs the commands it suggests.",
                                     epilog='Example: nmap -sV 10.10.10.5 | nullsage "explain this"')
    parser.add_argument("question", nargs="*", help="leave empty to start a chat")
    parser.add_argument("--add", nargs="+", metavar="FILE", help="add documents (.txt .md .pdf .html)")
    parser.add_argument("--list", action="store_true", help="show loaded documents")
    args = parser.parse_args(argv)
    question = " ".join(args.question).strip()

    if args.add or args.list:
        files = []
        for path in args.add or []:
            try:
                files.append(read_file(path))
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
                print(f"{chunks:5d} chunks  {terminal.printable(name)}")
        return 0 if ok else 1

    piped = "" if sys.stdin.isatty() else sys.stdin.buffer.read().decode("utf-8", errors="replace").strip()
    if piped and (question or "\n" in piped):
        question = f"{question or 'Explain this output.'}\n```\n{piped}\n```"
    question = question or piped

    if question:
        if show_skill(question):
            return 0
        return 0 if terminal.show_answer(connect().answer([{"role": "user", "content": question}])) else 1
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

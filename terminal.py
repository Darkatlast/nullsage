"""
terminal.py: how the terminal version looks and reads input. One accent colour, the rest is
white and grey. Answers are formatted while they are still being written.
"""

import re
import sys
import time

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.styles import Style
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.spinner import Spinner
from rich.table import Table
from rich.text import Text

COLOUR = "#5fafd7"  # the only colour: change it here
ACCENT, SOFT = f"bold {COLOUR}", "bright_black"
LOGO = "█▄▀ ▄▀█ █   █   ▄▀█ █\n█ █ █▀█ █▄▄ █   █▀█ █"


def console(stderr=False) -> Console:
    return Console(file=sys.stderr if stderr else sys.stdout, highlight=False, markup=False, emoji=False)


def printable(text: str) -> str:
    """Remove control characters, so scanned hosts cannot send commands to the terminal."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)


def inline(text: str, style: str = "") -> Text:
    """**bold** and `code` as styled text."""
    result = Text(style=style)
    for part in re.split(r"(`[^`\n]+`|\*\*[^*\n]+\*\*)", text):
        if len(part) > 2 and part[0] == part[-1] == "`":
            result.append(part[1:-1], COLOUR)
        elif len(part) > 4 and part.startswith("**") and part.endswith("**"):
            result.append(part[2:-2], "bold")
        else:
            result.append(part)
    return result


class Formatter:
    """Turns an answer into styled lines, one at a time."""

    def __init__(self):
        self.in_code, self.indent = False, 0

    def line(self, line: str):
        """Return (what to print or None, True when the terminal must not break the line)."""
        fence = re.match(r"(\s*)```", line)
        if fence:
            self.in_code, self.indent = not self.in_code, len(fence[1])
            return None, False
        if self.in_code:  # no frame and no added line breaks, so a command can be copied as it is
            spaces = len(line) - len(line.lstrip(" "))
            return Text("  " + line[min(spaces, self.indent):], COLOUR), True
        heading = re.match(r"(#{1,6})\s+(.*)", line)
        if heading:
            return inline(heading[2], ACCENT if len(heading[1]) == 1 else "bold"), False
        item = re.match(r"(\s*)([-*•]|\d+[.)])\s+(.*)", line)
        if item:
            marker = "•" if item[2] in "-*•" else item[2]
            row = Table.grid(padding=(0, 1))
            row.add_column(no_wrap=True)
            row.add_column(overflow="fold")
            row.add_row(Text(" " * (len(item[1]) + 1) + marker, SOFT), inline(item[3]))
            return row, False
        return inline(line, "bold" if line.startswith("⚠") else ""), False


def show_text(text: str):
    """Print finished Markdown, such as a cheat sheet."""
    if not sys.stdout.isatty():
        print(printable(text))
        return
    out, formatter = console(), Formatter()
    for line in printable(text).split("\n"):
        shown, whole = formatter.line(line)
        if shown is not None:
            out.print(shown, soft_wrap=whole)


class _Waiting:
    """Spinner with the seconds so far. The first word can take a while on a small computer."""

    def __init__(self, label: str):
        self.label, self.start, self.spinner = label, time.monotonic(), Spinner("dots", style=COLOUR)

    def __rich__(self):
        self.spinner.update(text=Text(f"{self.label} {time.monotonic() - self.start:.0f}s", SOFT))
        return self.spinner


def waiting(label: str, stderr=False) -> Live:
    return Live(_Waiting(label), console=console(stderr), transient=True, refresh_per_second=8)


def show_answer(events) -> str:
    """Print an answer while it is written. Returns the text; Ctrl+C stops it."""
    if not sys.stdout.isatty():
        return _show_plain(events)
    text, current, formatter, stopped, start = "", "", Formatter(), False, time.monotonic()
    with waiting("Thinking...") as live:
        out = live.console
        try:
            for event in events:
                if event.get("meta"):
                    out.print(Text(re.sub(r"^\W+", "", printable(event["meta"])), SOFT), end="\n\n")
                if event.get("text"):
                    text += event["text"]
                    *finished, current = (current + printable(event["text"])).split("\n")
                    for line in finished:
                        shown, whole = formatter.line(line)
                        if shown is not None:
                            out.print(shown, soft_wrap=whole)
                    live.update(_preview(current, formatter.in_code))
        except KeyboardInterrupt:
            stopped = True
        finally:
            events.close()
            live.update(Text(""))
        if current:
            shown, whole = formatter.line(current)
            if shown is not None:
                out.print(shown, soft_wrap=whole)
    out.print()
    out.print(Text(f"{'Stopped after' if stopped else 'Took'} {time.monotonic() - start:.0f}s", SOFT))
    return text


def _preview(line: str, in_code: bool):
    """The line that is still being written."""
    return Text(("  " if in_code else "") + line, COLOUR if in_code else "").append("▌", SOFT)


def _show_plain(events) -> str:
    """For pipes and files: only the text."""
    text = ""
    try:
        for event in events:
            if event.get("meta"):
                print(printable(event["meta"]) + "\n", flush=True)
            if event.get("text"):
                text += event["text"]
                print(printable(event["text"]), end="", flush=True)
    except KeyboardInterrupt:
        print(" [stopped]", end="")
    finally:
        events.close()
    print()
    return text


def clear_screen():
    """Start on an empty screen. What was on it moves up into the scrollback and is not lost."""
    out = console()
    out.print("\n" * (out.height - 1))
    out.clear()


def show_banner(model: str, documents: int, skills: int):
    details = Table.grid(padding=(0, 2))
    for name, value in (("Model", model), ("Documents", str(documents)), ("Skills", f"{skills}, type /skills")):
        details.add_row(Text(name, SOFT), Text(printable(value)))
    body = Group(Text(LOGO, ACCENT), Text("\nOffline security assistant. It never runs commands.\n", SOFT), details)
    out = console()
    out.print()
    out.print(Panel(body, border_style=SOFT, padding=(1, 2), expand=False))
    out.print(inline("Ask a question, or type `/` to see the commands.", SOFT))


def show_table(title: str, rows, note: str = ""):
    """rows: (name, description) or (name, description, group). Each group gets a heading."""
    if not sys.stdout.isatty():
        for name, description, *_ in rows:
            print(f"{printable(name)}\t{printable(description)}")
        return
    out, table = console(), Table.grid(padding=(0, 3))
    table.add_column(no_wrap=max((len(n) for n, *_ in rows), default=0) < 30, overflow="fold")
    table.add_column()
    last = ""
    for name, description, *group in rows:
        if group and group[0] != last:
            last = group[0]
            table.add_row()
            table.add_row(Text(last, "bold"))
        table.add_row(Text("  " + printable(name), COLOUR), Text(printable(description)))
    if title:
        out.print(Text(title, ACCENT))
    out.print(table)
    if note:
        out.print()
        out.print(inline(note, SOFT))


def notice(text: str, style: str = SOFT):
    console().print(inline(printable(text), style))


class _Menu(Completer):
    """The suggestions under the input: commands after "/", files after "/add "."""

    def __init__(self, commands, list_files):
        self.commands, self.list_files = commands, list_files

    def get_completions(self, document, _):
        typed = document.text_before_cursor.lstrip()
        if typed.lower().startswith("/add "):
            path = typed[5:].lstrip()
            for match in self.list_files(path):
                yield Completion(match, start_position=-len(path))
        elif typed.startswith("/") and " " not in typed:
            for name, description, aliases in self.commands:
                if any(word.startswith(typed.lower()) for word in (name, *aliases)):
                    yield Completion(name, start_position=-len(typed), display_meta=description)


class Input:
    """The question line. commands: (name, description, aliases) for the suggestions."""

    def __init__(self, commands, list_files):
        self.session = PromptSession(
            completer=_Menu(commands, list_files), complete_while_typing=True, reserve_space_for_menu=10,
            style=Style.from_dict({
                "prompt": f"{COLOUR} bold",
                "completion-menu": "bg:#262626 #d0d0d0",
                "completion-menu.completion.current": f"noreverse bg:{COLOUR} #000000",
                "completion-menu.meta.completion": "bg:#262626 #8a8a8a",
                "completion-menu.meta.completion.current": f"noreverse bg:{COLOUR} #000000",
                "scrollbar.background": "bg:#262626", "scrollbar.button": "bg:#585858"}))

    def ask(self, skill: str) -> str:
        print()
        return self.session.prompt([("class:prompt", f"{skill} ❯ " if skill else "❯ ")]).strip()

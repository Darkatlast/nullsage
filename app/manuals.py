"""
manuals.py: looks things up in what is already installed on this computer: the manual pages
of the security tools and Kali's copy of Exploit-DB. Nothing is downloaded, and suggested
commands are never run: only 'man' and the fixed help commands below are.
"""

import csv
import functools
import os
import re
import shlex
import subprocess
from typing import Dict, List, Tuple

CANDIDATES = 12       # manual entries compared by meaning, after a quick keyword search
KEYWORD_WEIGHT = 0.4  # how much shared words count next to meaning

TOOLS = set("""
aircrack-ng aireplay-ng airmon-ng airodump-ng binwalk cewl crunch curl dig dirb dnsenum dnsrecon
exiftool feroxbuster ffuf fierce gobuster hashcat hashid hydra john masscan medusa msfconsole msfvenom
nc netcat nikto nmap nping proxychains4 radare2 recon-ng rpcclient searchsploit smbclient smbmap socat
sqlmap tcpdump tshark wfuzz whatweb whois wifite wireshark wpscan
""".split())

# These manual pages leave out options, so the tool's own help screen is added.
HELP_COMMANDS = {
    "gobuster": [["gobuster", mode, "--help"] for mode in ("dir", "dns", "vhost")],
    "john": [["john"], ["john", "--list=hidden-options"]],
    "nikto": [["nikto", "-Help"]],
    "searchsploit": [["searchsploit", "--help"]],
    "smbmap": [["smbmap", "--help"]],
    "sqlmap": [["sqlmap", "-hh"]],
    "wfuzz": [["wfuzz", "--help"]],
    "wifite": [["wifite", "-h", "-v"]],
    "wpscan": [["wpscan", "-hh"]],
}

EXPLOIT_DB = "/usr/share/exploitdb/files_exploits.csv"


def _run(command: List[str]) -> str:
    env = {**os.environ, "MANWIDTH": "1000", "LC_ALL": "C.UTF-8", "MANPAGER": "cat", "PAGER": "cat"}
    try:
        done = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT if command[0] != "man" else subprocess.DEVNULL, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    text = done.stdout.decode("utf-8", errors="ignore")
    return re.sub(r"\x1b\[[0-9;]*m|.\x08", "", text)


@functools.lru_cache(maxsize=16)
def read_manual(tool: str) -> str:
    """Text of the tool's manual page, or "" when there is none."""
    if tool not in TOOLS:
        return ""
    text = _run(["man", "--nh", "--nj", tool])
    for command in HELP_COMMANDS.get(tool, []) if text else []:
        text += "\n\n" + _run(command)
    return text


def tools_in(text: str) -> List[str]:
    """Tools named in the text that have a manual here, in order of appearance."""
    words = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())
    return [w for w in dict.fromkeys(words) if w in TOOLS and read_manual(w)]


def _shorten(entry: str, max_chars: int = 180) -> str:
    return entry if len(entry) <= max_chars else entry[:max_chars].rsplit(" ", 1)[0] + "..."


@functools.lru_cache(maxsize=16)
def _entries(tool: str) -> tuple:
    """The tool's manual as option entries and paragraphs, one line each."""
    entries, current, waiting = [], [], False   # waiting: option seen, its description not yet
    for line in read_manual(tool).splitlines():
        is_option = re.match(r"\s*-{1,2}[A-Za-z0-9]", line) is not None
        if current and not waiting and (is_option or not line.strip()):
            entries.append(" ".join(current))
            current = []
        if line.strip():
            waiting = is_option and not re.search(r"\S(?: {2,}|\t|: )\S", line.strip()) and len(line.split()) < 6
            current.append(re.sub(r"\s+", " ", line.strip()))
    if current:
        entries.append(" ".join(current))
    return tuple(dict.fromkeys(_shorten(e) for e in entries if len(e) > 15))


def look_up(question: str, max_chars: int = 600) -> Tuple[str, List[str]]:
    """Return (matching manual entries, list of manuals used) for the tools named in the question."""
    texts, used = [], []
    tools = tools_in(question)[:2]
    for tool in tools:
        chosen, size = [], 0
        for i in _rank(tool, question):
            if size + len(_entries(tool)[i]) > max_chars // len(tools):
                break
            chosen.append(i)
            size += len(_entries(tool)[i])
        if chosen:
            texts.append(f"[Source: {tool} manual]\n" + "\n".join(_entries(tool)[i] for i in chosen))
            used.append(f"{tool} manual")
    return "\n\n".join(texts), used


def _rank(tool: str, question: str) -> List[int]:
    """Positions of the best entries: a quick keyword search, then sorted by meaning."""
    from knowledge_base import embed, keyword_share  # here, so cheat sheets open without the database
    entries = _entries(tool)
    rest = re.sub(rf"\b{re.escape(tool)}\b", " ", question, flags=re.I)
    shares = keyword_share(rest, entries)
    score = {i: share + (0.35 if entries[i].startswith("-") else 0) for i, share in enumerate(shares) if share >= 0.15}
    candidates = sorted(score, key=lambda i: (-score[i], i))[:CANDIDATES]
    if not candidates:
        return []
    asked, *vectors = embed([question] + [entries[i] for i in candidates])
    meaning = [sum(a * b for a, b in zip(asked, vector)) for vector in vectors]
    return [i for _, i in sorted((-m - KEYWORD_WEIGHT * score[i], i) for m, i in zip(meaning, candidates))]


# ---------------------------------------------------------------- checking suggested commands
@functools.lru_cache(maxsize=16)
def _known_flags(tool: str) -> frozenset:
    text = read_manual(tool)
    known = set(re.findall(r"(?<![\w-])--?[A-Za-z0-9](?:[\w-]*\w)?", text))
    for group in re.findall(r"--\w+(?:/\w+)+", text):       # wfuzz: --hc/hl/hw/hh
        known.update("--" + name for name in group[2:].split("/"))
    for name in re.findall(r"--\[no-\]([\w-]*\w)", text):  # wpscan: --[no-]update
        known.update((f"--{name}", f"--no-{name}"))
    if tool == "nikto":                                    # accepts shortened names: -h for -host
        known.update(flag[:n] for flag in list(known) for n in range(2, len(flag)))
    return frozenset(known)


def _is_known(flag: str, known: set) -> bool:
    flag = flag.split("=")[0]
    if flag in known or not re.match(r"--?[A-Za-z0-9]", flag):
        return True
    if flag.startswith("--"):
        return False
    short = flag[:2]
    if short in known and not flag[2:3].isalpha():      # value attached: -p80, -T4, -p-
        return True
    if all(f"-{letter}" in known for letter in flag[1:]):  # combined: -vV
        return True
    return len(flag) > 3 and all(short + letter in known for letter in flag[2:])  # nmap -sCV


def _commands(answer: str) -> List[List[str]]:
    """Commands in the answer's code blocks and inline code, split into words."""
    blocks = answer.split("```")
    lines = []
    for number, block in enumerate(blocks):
        if number % 2:
            block = re.sub(r"\\\n", " ", block)
            if number == len(blocks) - 1:       # the answer was cut off here: ignore the last word
                block = re.sub(r"\S+$", "", block)
            lines += block.splitlines()
        else:
            lines += re.findall(r"`([^`\n]+)`", block)
    commands = []
    for line in lines:
        line = re.sub(r"^\s*(?:\S*[$#]\s+)?", "", line)
        for part in re.split(r"\|\|?|&&|;", line):
            try:
                words = shlex.split(part, comments=True)
            except ValueError:
                words = part.split()
            while words and words[0] in ("sudo", "proxychains4", "time"):
                words = words[1:]
            if words:
                commands.append(words)
    return commands


def unknown_flags(answer: str) -> Dict[str, List[str]]:
    """Options in the answer's commands that the installed tool's manual does not mention."""
    problems = {}
    for tool, *arguments in _commands(answer):
        if tool in TOOLS and read_manual(tool):
            known = _known_flags(tool)
            for word in arguments:
                if word.startswith("-") and not _is_known(word, known):
                    problems.setdefault(tool, [])
                    if word not in problems[tool]:
                        problems[tool].append(word)
    return problems


# ---------------------------------------------------------------- Exploit-DB
_EXPLOIT_REQUEST = re.compile(
    r"^(?:searchsploit|(?:(?:please|can|you|find|search|show|me|list|are|is|there|any|an|known|public|what|which)\s+)*"
    r"exploits?\s+(?:(?:exist|are|there|available)\s+)*(?:for|against))\s+(.+)", re.I)


@functools.lru_cache(maxsize=1)
def _exploits() -> list:
    try:
        with open(EXPLOIT_DB, encoding="utf-8", errors="ignore", newline="") as f:
            return [(row["id"], row["description"], row["codes"], row["file"]) for row in csv.DictReader(f)]
    except (OSError, KeyError):
        return []


def find_exploits(question: str, limit: int = 8) -> str:
    """List matching Exploit-DB entries when the question asks for a CVE or for exploits
    of a named product, else "". Nothing is generated by the AI model here."""
    cves = {c.upper() for c in re.findall(r"cve-\d{4}-\d{4,}", question, re.I)}
    request = _EXPLOIT_REQUEST.search(question.strip())
    if cves:
        wanted = ", ".join(sorted(cves))
        found = [e for e in _exploits() if cves & set(e[2].upper().split(";"))]
    elif request:
        wanted = request[1].strip(" ?.!\"'")
        words = [w for w in re.findall(r"[a-z0-9][a-z0-9.]*", wanted.lower())
                 if w not in {"the", "a", "an", "version", "server", "my", "lab", "in", "on", "service"}]
        found = [e for e in _exploits() if words and all(
            re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", e[1].lower()) for w in words)]
    else:
        return ""
    if not _exploits() or (cves and not found):
        return ""
    if not found:
        return f"No entry for \"{wanted}\" in the Exploit-DB copy on this computer. Try only the product name."
    lines = [f"- EDB-{id_}: {title}" for id_, title, _, _ in found[:limit]]
    more = f"\n...and {len(found) - limit} more: searchsploit {wanted}" if len(found) > limit else ""
    return (f"Exploit-DB entries for {wanted}:\n\n" + "\n".join(lines) + more +
            f"\n\nRead one with: searchsploit -x {found[0][0]}\n"
            "Use them only on systems you own or may test. The usual defence is to update the affected software.")

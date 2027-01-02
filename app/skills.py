"""
skills.py: slash commands such as /nmap. Every skill is a Markdown file in skills/ with tested
commands. Add your own by saving a file there: skills/mytool.md becomes /mytool.

    /skills                       list all skills
    /nmap                         show the cheat sheet, without the AI model
    /nmap how do I scan UDP?      ask the AI, which gets the matching parts of the sheet
"""

import functools
import re
from difflib import get_close_matches
from pathlib import Path
from typing import Dict, List, NamedTuple, Tuple

import manuals

FOLDER = Path(__file__).resolve().parent.parent / "skills"


class Skill(NamedTuple):
    name: str
    description: str
    aliases: List[str]
    group: str
    text: str


def all_skills() -> Dict[str, Skill]:
    found = {}
    for path in sorted(FOLDER.glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        settings = {}
        head = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if head:
            settings = dict(re.findall(r"^(\w+):[ \t]*(.*)$", head[1], re.M))
            text = text[head.end():]
        aliases = [a.strip().lower() for a in settings.get("aliases", "").split(",") if a.strip()]
        name = path.stem.lower()
        found[name] = Skill(name, settings.get("description", ""), aliases,
                            settings.get("group", "Other").strip(), text.strip())
    return found


def grouped() -> List[Skill]:
    """All skills, those of the same group together."""
    order = ["Network", "Web", "Passwords", "Exploits", "Wi-Fi"]
    return sorted(all_skills().values(), key=lambda s: (order.index(s.group) if s.group in order else len(order), s.group, s.name))


def find(word: str) -> str:
    """Name of the skill for a word such as "nmap" or "burp", or "" when there is none.
    A tool with a manual but no cheat sheet works too."""
    word = word.lower()
    for skill in all_skills().values():
        if word == skill.name or word in skill.aliases:
            return skill.name
    return word if word in manuals.TOOLS and manuals.read_manual(word) else ""


def similar(word: str) -> str:
    """The skill that was probably meant by a mistyped word, or ""."""
    names = {n: s.name for s in all_skills().values() for n in (s.name, *s.aliases)}
    match = get_close_matches(word.lower(), names, n=1, cutoff=0.7)
    return names[match[0]] if match else ""


def split_command(message: str) -> Tuple[str, str]:
    """"/nmap scan UDP" -> ("nmap", "scan UDP"). Without a known skill: ("", message)."""
    command = re.match(r"\s*/([A-Za-z0-9][\w-]*)(?:\s+(.*))?\s*$", message, re.S)
    name = find(command[1]) if command else ""
    return (name, (command[2] or "").strip()) if name else ("", message)


def sheet(name: str) -> str:
    """The cheat sheet as Markdown."""
    skill = all_skills().get(name)
    if skill:
        return f"# {skill.name}\n{skill.description}\n\n{skill.text}"
    return f"# {name}\nThere is no cheat sheet for {name} yet, but its manual is installed.\n\nAsk with `/{name} your question`."


def overview() -> str:
    """All skills as Markdown."""
    lines = [f"- `/{s.name}` {s.description}" for s in grouped()]
    return ("# Skills\n" + "\n".join(lines) +
            "\n\nType `/nmap` for a cheat sheet, or `/nmap your question` to ask the AI about it.")


@functools.lru_cache(maxsize=32)
def _vectors(entries: tuple) -> list:
    from knowledge_base import embed
    return embed(list(entries))


def look_up(name: str, question: str, max_chars: int = 600) -> str:
    """The parts of the cheat sheet that fit the question best."""
    from knowledge_base import embed, keyword_share
    skill = all_skills().get(name)
    entries = tuple(e.strip() for e in re.split(r"^## ", skill.text, flags=re.M) if e.strip()) if skill else ()
    if not entries:
        return ""
    asked = embed([question])[0]
    score = [sum(a * b for a, b in zip(asked, vector)) + manuals.KEYWORD_WEIGHT * share
             for vector, share in zip(_vectors(entries), keyword_share(question, list(entries)))]
    chosen, size = [], 0
    for i in sorted(range(len(entries)), key=lambda i: -score[i])[:3]:
        if chosen and size + len(entries[i]) > max_chars:
            break
        chosen.append(entries[i][:max_chars])
        size += len(entries[i])
    return "\n\n".join(chosen)

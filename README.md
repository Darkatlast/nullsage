# Local RAG Cybersecurity Assistant

A private AI chatbot that runs completely offline, made for learning cybersecurity and Kali Linux. It runs **Qwen2.5-1.5B-Instruct** locally on the CPU through llama.cpp, answers in a web page or in the terminal, and grounds them in your own documents (ChromaDB retrieval). After a one-time setup it needs no internet connection. It answers in English, Roman Urdu or Urdu.

> **Independent project.** Not affiliated with, endorsed by or an official product of OffSec or the Kali Linux project. Kali Linux is a trademark of OffSec.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![llama.cpp](https://img.shields.io/badge/llama.cpp-GGUF-orange)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green?logo=fastapi)
![ChromaDB](https://img.shields.io/badge/VectorDB-ChromaDB-purple)

---

## Architecture Overview

```
User question / uploaded document (.txt .md .pdf .html)
               │
               ▼
   ┌───────────────────────┐
   │     Web interface     │  index.html
   └───────────┬───────────┘
               │ HTTP POST / Server-Sent Events (SSE)
               ▼
   ┌───────────────────────┐   1. search local documents   ┌──────────────────────┐
   │    FastAPI server     │ ────────────────────────────▶ │   ChromaDB storage   │
   │      server.py        │                               │  (all-MiniLM-L6-v2)  │
   └───────────┬───────────┘                               └──────────────────────┘
               │ 2. add the best 1-2 matches to the question
               ▼
   ┌───────────────────────┐
   │ Qwen2.5-1.5B Q4_K_M   │  llm_backend.py (llama.cpp, CPU)
   │ cybersecurity prompt  │
   └───────────────────────┘
```

---

## Key Features

- **Runs on a normal laptop:** Qwen2.5-1.5B quantised to 4-bit (Q4_K_M) needs no GPU. The whole server uses about 2.2 GB of RAM.
- **Completely offline:** no web search, no telemetry, no downloads after setup. `tests/test_offline.py` proves it by running the app with the network cut off.
- **Cybersecurity assistant:** the system prompt asks for step-by-step explanations with exact commands, what each flag does, and how to defend against the attack. It assumes you are working in a lab, a CTF or on systems you are authorised to test.
- **Answers grounded in your documents:** retrieved chunks are found by meaning and by keyword, and the page shows which documents were used. Answers that do not come from your documents are marked as general knowledge.
- **Ships with a Kali Linux knowledge pack:** a hand-written Kali reference (setup, nmap, Metasploit, Burp, sqlmap, Hashcat, Hydra, aircrack-ng, privilege escalation, Active Directory, OSINT, forensics, practice labs), a history of hacking (phone phreaking, the Morris worm, Kevin Mitnick, Stuxnet, WannaCry and more), plus the OWASP Top 10 and official Kali tool pages.
- **Offline manuals:** when a question names a tool such as nmap, hydra or sqlmap, the matching entries of its installed manual page are used. Options in the answer that the manual does not mention are reported with a ⚠ warning.
- **Offline exploit search:** `exploits for vsftpd 2.3.4` or a CVE number lists the matching entries of Kali's local Exploit-DB copy. This list comes straight from the database, not from the AI.
- **Chat page:** formatted answers, code blocks with a Copy button, and sources you can open to see the passage that was used and the full text. The chat is kept in your browser, so it survives a refresh; **Clear History** deletes it there.
- **Document manager:** the **Documents** button lists everything that is loaded. Click a name to read it, or delete it from the assistant; the original file is not touched. Running `setup_offline.py` again brings deleted knowledge pack documents back.
- **Skills:** type `/nmap`, `/burpsuite`, `/sqlmap` and so on for a cheat sheet of tested commands, or `/nmap how do I scan all ports?` to ask the AI about it. There are 20 skills, they work on the chat page and in the terminal, and you can add your own.
- **Terminal version:** a chat with command suggestions, ask one question, or pipe a tool's output into it: `nmap -sV 10.10.10.5 | kali-ai "explain this"`. It never runs the commands it suggests. Very long output is read in up to 3 parts.
- **Long chats never overflow the context:** older messages are dropped automatically to fit the 2048-token window.
- **Streaming replies** over Server-Sent Events, with in-browser uploads of `.txt`, `.md`, `.pdf` and `.html` files.
- **Multilingual:** replies in English, Roman Urdu or Urdu script to match the user.

---

## Project Structure

```text
├── assistant.py               # Answers questions: system prompt, document search, pasted tool output
├── manuals.py                 # Manual pages, option check and Exploit-DB search
├── server.py                  # Web version (FastAPI): /chat (SSE streaming), /upload, /documents, /source
├── kali_ai.py, kali-ai        # Terminal version and its start script
├── terminal.py                # Colours and layout of the terminal version
├── skills.py, skills/         # Slash commands such as /nmap, one Markdown file per tool
├── llm_backend.py             # llama.cpp GGUF backend, history trimming
├── knowledge_base.py          # Text extraction, chunking, ChromaDB indexing and retrieval
├── setup_offline.py           # Run once with internet: downloads the models, loads the knowledge pack
├── tests/test_offline.py      # Runs the app with the network cut off
├── ingest_folder.py           # CLI: load folders, URLs and URL lists into the knowledge base
├── knowledge/
│   ├── cybersecurity/
│   │   └── kali_linux.md      # Kali Linux reference
│   └── cyber_urls.txt         # OWASP Top 10 + Kali docs to index
├── index.html                 # Chat page: formatted answers, source viewer, document manager, upload, Stop button
└── requirements.txt
```

---

## Getting Started

### 1. Prerequisites
- Python 3.10 or higher
- About 3 GB of free RAM
- Linux, macOS, or Windows (WSL2 recommended)

### 2. Set up the environment

```bash
git clone https://github.com/Darkatlast/kali-offline-assistant.git
cd kali-offline-assistant

python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Download everything once

```bash
python setup_offline.py
```

This downloads the AI model (1.1 GB) and the search model (80 MB) into the project folder and loads the knowledge pack. It is the only step that needs internet. To check that the app works without a connection:

```bash
python tests/test_offline.py
```

### 4. Run the server

```bash
python server.py
```

Open http://127.0.0.1:8000 in your browser.

### 5. Use it in the terminal

Make the command available from any folder (once):

```bash
mkdir -p ~/.local/bin && ln -s "$PWD/kali-ai" ~/.local/bin/kali-ai
```

```bash
kali-ai                                        # start a chat
kali-ai "how do I scan all ports with nmap?"   # ask one question
nmap -sV 10.10.10.5 | kali-ai "explain this"   # explain a tool's output
kali-ai /nmap                                  # show a tool's cheat sheet
kali-ai --add notes.pdf                        # add a document
kali-ai --list                                 # show loaded documents
```

In the chat, type `/` to see all commands, and pick one with the arrow keys. `/nmap` opens a skill: your next questions are about that tool until you type `/back`.

If the web version is running, the terminal version uses its loaded model. Otherwise it loads the model itself, which takes a few seconds.

---

## Adding your own knowledge

Drop notes, CTF write-ups or PDFs into `knowledge/cybersecurity/` (or any folder) and load them:

```bash
python ingest_folder.py knowledge/cybersecurity                    # a folder of .txt .md .pdf .html
python ingest_folder.py --url https://www.kali.org/tools/hashcat/  # a single web page or PDF
python ingest_folder.py --urls-file knowledge/cyber_urls.txt       # a list of URLs
python ingest_folder.py --list                                     # what is indexed
python ingest_folder.py --remove kali_linux.md                     # remove a source
```

Re-running is safe: a document that is loaded again replaces its old chunks. Restart `server.py` afterwards. You can also upload files from the chat page.

Pages that are rendered with JavaScript come back empty. That is why the OWASP Top 10 is loaded from its Markdown files on GitHub and not from owasp.org.

### Adding your own skill

Save a Markdown file in `skills/`. `skills/mytool.md` becomes `/mytool`:

````markdown
---
description: What the tool is for
group: Web
aliases: mt
---

## Do one task
```bash
mytool --option target
```
Explain the options here.
````

---

## Configuration

| Setting | Where | Default |
|---|---|---|
| Model file | `GGUF_PATH` environment variable or `llm_backend.py` | `gguf_models/qwen2.5-1.5b-instruct-q4_k_m.gguf` |
| Context window | `N_CTX` in `llm_backend.py` | 2048 tokens |
| CPU threads | `N_THREADS` environment variable | one per physical core for writing the answer, all hardware threads for reading the prompt |
| System prompt | `SYSTEM_PROMPT` in `assistant.py` | cybersecurity assistant |
| Match rules | `MEANING_CUTOFF` and the lines below it in `knowledge_base.py` | 0.55 cosine distance, or enough shared keywords |
| Chunk size | `chunk_text` in `knowledge_base.py` | up to 800 characters, split at headings and code blocks |

Chats are logged to `chat_log.jsonl` (git-ignored) for review only. They are unverified model output, so don't fine-tune on them.

---

## Limitations

- The ⚠ check only finds options that do not exist in the installed version. A command without a warning can still be the wrong one for the job.
- Manuals and exploit search need `man` pages and the `exploitdb` package, which Kali has. On other systems these two features are simply skipped.
- Small models sometimes mix up details, for example giving one user's password as another's, or reply in English to Roman Urdu questions. Check passwords, flags and commands against your notes before using them.
- The embedder is English-only, so Urdu questions may not find English documents. `paraphrase-multilingual-MiniLM-L12-v2` fixes this at the cost of about 600 MB more RAM.
- On a 2-core virtual machine the first word appears after about 10 to 25 seconds (longest when a manual page is used), then about 10 tokens per second.

---

## Legal

Use the techniques and tools described here only on systems you own or have written permission to test.

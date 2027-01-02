# NullSage - Local RAG Assistant

An offline AI assistant for learning cybersecurity on Kali Linux. It runs a small language model on your own computer and answers from your documents and the manuals of your installed tools. After setup, it needs no internet connection.

![NullSage answering a question in the browser](docs/screenshot.png)

## Features

- Runs on a normal laptop or virtual machine, without a graphics card
- Works in the browser and in the terminal
- Shows which documents and manuals each answer is based on
- Has 20 cheat sheets for common tools, opened with commands such as `/nmap`
- Explains the output of tools, for example an nmap scan
- Warns about command options that are not in the installed tool's manual
- Searches Kali's local copy of Exploit-DB
- Never runs the commands it suggests

## Installation

You need Python 3.10 or newer, about 3 GB of free memory and 2 GB of disk space.

```bash
git clone https://github.com/Darkatlast/nullsage.git
cd nullsage
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app/setup_offline.py
```

The last step downloads the AI model, the search model and the reference documents. It is the only step that needs internet, apart from the installation of the packages.

## Usage

### Browser

```bash
python app/server.py
```

Open http://127.0.0.1:8000.

### Terminal

Make the command available in every folder:

```bash
mkdir -p ~/.local/bin
ln -s "$PWD/nullsage" ~/.local/bin/nullsage
```

Then use it like this:

```bash
nullsage                                        # start a chat
nullsage "how do I scan all ports with nmap?"   # ask one question
nmap -sV 10.10.10.5 | nullsage "explain this"   # explain a tool's output
```

### Skills

A skill is a cheat sheet for one tool. Type `/skills` to list them.

| Command | Result |
|---|---|
| `/nmap` | Shows the cheat sheet |
| `/nmap how do I scan UDP ports?` | Asks the AI, using the cheat sheet and the manual |

To add your own, save a Markdown file in `skills/`. The file `skills/mytool.md` becomes `/mytool`. Use an existing file as a template.

### Documents

During setup, NullSage downloads the reference pages listed in `knowledge/cyber_urls.txt`, such as the OWASP Top 10 and the Kali tool pages, and stores them locally for offline use. To include more pages, add their addresses to this file and run `python app/setup_offline.py` again.

To use your own files (`.txt`, `.md`, `.pdf` or `.html`):

1. Copy them into `knowledge/cybersecurity/`. Git ignores files you add there, so they stay private.
2. Load them: `python app/ingest_folder.py knowledge/cybersecurity`
3. Restart NullSage.

You can also create folders for other topics, such as `knowledge/networking/` or `knowledge/programming/`. Load each one the same way, and give every file a different name.

For a single file, use **Upload** in the browser or run `nullsage --add notes.pdf`. No restart is needed.

## How it works

1. Your question is compared with the loaded documents, by meaning and by keyword.
2. If it names a tool, the matching parts of its manual and cheat sheet are added.
3. The model writes the answer from these passages.
4. Every option in the suggested commands is checked against the manual.

NullSage uses Qwen2.5-1.5B-Instruct through llama.cpp, ChromaDB for the document search, and FastAPI for the web version.

## File structure

```text
nullsage/
├── nullsage                 # starts the terminal version
├── app/
│   ├── nullsage.py          # terminal version
│   ├── terminal.py          # terminal look and input
│   ├── server.py            # web version
│   ├── index.html           # web page
│   ├── assistant.py         # answers questions
│   ├── llm_backend.py       # runs the AI model
│   ├── knowledge_base.py    # document search
│   ├── manuals.py           # manual pages and Exploit-DB
│   ├── skills.py            # loads the cheat sheets
│   ├── ingest_folder.py     # loads documents
│   └── setup_offline.py     # first-time setup
├── skills/                  # cheat sheets, one file per tool
├── knowledge/               # documents and the list of web pages to load
├── tests/                   # offline tests
├── docs/                    # README screenshot
└── data/                    # created on your computer, ignored by Git
    ├── gguf_models/         # AI model
    ├── models/              # search model
    ├── rag_storage/         # document database
    └── chat_log.jsonl       # your questions and answers
```

## Settings

| Setting | Default |
|---|---|
| `GGUF_PATH` (environment variable) | The Qwen model in `data/gguf_models/` |
| `N_THREADS` (environment variable) | One thread per processor core |
| `N_CTX` in `app/llm_backend.py` | 2048 tokens |
| `SYSTEM_PROMPT` in `app/assistant.py` | Instructions for the assistant |

## Tests

```bash
python tests/test_offline.py
```

On Linux, the tests run with the network switched off, which shows that nothing depends on a connection.

## Limitations

- Small models make mistakes. Check commands before you use them.
- An option can exist and still be the wrong one for the job, so no warning does not mean the command is right.
- On a virtual machine with two cores, an answer takes about 30 to 60 seconds.
- Manual lookup needs `man`, and exploit search needs the `exploitdb` package. Kali includes both.
- Questions and answers are saved in `data/chat_log.jsonl` on your computer.

## Legal

Use NullSage only on systems you own or have permission to test.

NullSage is an independent project, not affiliated with OffSec.

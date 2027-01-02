"""
llm_backend.py: runs the local GGUF model with llama.cpp. No internet is used.
"""

import atexit
import os
import threading
from typing import Generator

N_CTX = 2048
# llama.cpp is not safe to call from two requests at once.
_gen_lock = threading.Lock()

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Override with the GGUF_PATH environment variable to try another model.
GGUF_PATH = os.environ.get("GGUF_PATH", os.path.join(PROJECT, "data", "gguf_models", "qwen2.5-1.5b-instruct-q4_k_m.gguf"))

_llm = None


def physical_cores() -> int:
    """Writing the answer is fastest with one thread per physical core. Halving the CPU count
    is wrong on a virtual machine, where every CPU is usually listed as its own core."""
    try:
        cores, package = set(), "0"
        with open("/proc/cpuinfo") as f:
            for line in f:
                key, _, value = line.partition(":")
                if key.strip() == "physical id":
                    package = value.strip()
                elif key.strip() == "core id":
                    cores.add((package, value.strip()))
        if cores:
            return len(cores)
    except OSError:
        pass
    return max(1, (os.cpu_count() or 2) // 2)


def _load():
    global _llm
    if not os.path.exists(GGUF_PATH):
        raise SystemExit(f"AI model not found: {GGUF_PATH}\nRun once with internet: python app/setup_offline.py")
    from llama_cpp import Llama
    threads = int(os.environ.get("N_THREADS") or physical_cores())
    print(f"[Backend] Loading {os.path.basename(GGUF_PATH)} ({threads} threads)...")
    _llm = Llama(
        model_path=GGUF_PATH,
        n_ctx=N_CTX,
        n_threads=threads,
        # Reading the prompt runs fastest on all hardware threads.
        n_threads_batch=os.cpu_count() or threads,
        verbose=False
    )
    atexit.register(_llm.close)  # frees the model cleanly at exit
    print("[Backend] Ready!")


def load():
    _load()


def is_loaded() -> bool:
    return _llm is not None


def get_backend() -> str:
    return "gguf" if _llm else "unknown"


def get_model_name() -> str:
    """Human-readable name of the loaded model, e.g. 'qwen2.5-1.5b-instruct-q4_k_m'."""
    return os.path.splitext(os.path.basename(GGUF_PATH))[0] if _llm else "unknown"


def count_tokens(text: str) -> int:
    return len(_llm.tokenize(text.encode("utf-8"), add_bos=False))


def trim_history(messages: list, max_tokens: int) -> list:
    """Keep the system message and the final user message, then add as many of
    the most recent turns as fit so prompt + reply stay inside the context window."""
    budget = N_CTX - max_tokens - 64  # headroom for template tokens
    system = [m for m in messages[:1] if m["role"] == "system"]
    rest = messages[len(system):]
    if not rest:
        return messages
    last, earlier = rest[-1], rest[:-1]
    used = sum(count_tokens(m["content"]) + 4 for m in system + [last])
    kept = []
    for msg in reversed(earlier):
        cost = count_tokens(msg["content"]) + 4
        if used + cost > budget:
            break
        kept.insert(0, msg)
        used += cost
    if used > budget:  # final message alone is too long: cut it from the front
        ids_budget = max(budget - (used - count_tokens(last["content"])), 128)
        last = {**last, "content": last["content"][-ids_budget * 3:]}
    return system + kept + [last]


def stream_generate(messages: list, max_tokens: int = 500, temperature: float = 0.7) -> Generator[str, None, None]:
    """Stream tokens from the loaded backend given a list of chat messages."""
    if _llm is None:
        yield "[Error] No model loaded."
        return
    messages = trim_history(messages, max_tokens)
    with _gen_lock:
        yield from _stream_gguf(messages, max_tokens, temperature)


def _stream_gguf(messages: list, max_tokens: int, temperature: float) -> Generator[str, None, None]:
    # Uses the chat template embedded in the GGUF file, so swapping models just works.
    stream = _llm.create_chat_completion(
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
        top_p=0.85,
        repeat_penalty=1.1,
        stream=True,
    )
    for chunk in stream:
        token = chunk["choices"][0]["delta"].get("content")
        if token:
            yield token

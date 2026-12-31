"""
setup_offline.py: run once with internet. Afterwards the assistant needs no connection.

    python setup_offline.py

It downloads the AI model and the search model into this folder, then loads the
knowledge pack. Running it again is safe: finished downloads are skipped.
"""

import os
import sys

GGUF_REPO = "Qwen/Qwen2.5-1.5B-Instruct-GGUF"
GGUF_FILE = "qwen2.5-1.5b-instruct-q4_k_m.gguf"


def main():
    print("[1/3] AI model")
    if os.path.exists(os.path.join("gguf_models", GGUF_FILE)):
        print("  already downloaded")
    else:
        from huggingface_hub import hf_hub_download
        hf_hub_download(GGUF_REPO, GGUF_FILE, local_dir="gguf_models")

    print("[2/3] Search model")
    import knowledge_base as kb
    kb.embedder._download_model_if_not_exists()
    (kb.MODEL_DIR / "onnx.tar.gz").unlink(missing_ok=True)  # only the unpacked copy is needed

    print("[3/3] Knowledge pack")
    import ingest_folder
    ingest_folder.ingest_folder("knowledge/cybersecurity")
    with open("knowledge/cyber_urls.txt", encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    failed = [url for url in urls if ingest_folder.ingest_url(url) == 0]

    if failed:
        print(f"\n[!] {len(failed)} page(s) could not be loaded. Run this again later to retry.")
        sys.exit(1)
    print("\n[+] Done. You can disconnect from the internet now.")


if __name__ == "__main__":
    main()

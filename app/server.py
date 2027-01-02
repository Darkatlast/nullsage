import json
from pathlib import Path
from typing import List
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import iterate_in_threadpool
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from knowledge_base import (delete_document, extract_text, ingest_raw_text, list_documents,
                            read_document, SUPPORTED_EXTENSIONS)
import assistant
import llm_backend
import manuals
import skills

ALLOWED_ORIGINS = {"http://127.0.0.1:8000", "http://localhost:8000"}

def only_own_page(request: Request):
    """Browsers send an Origin header with cross-site requests. Refuse every origin but our own page."""
    origin = request.headers.get("origin")
    if origin is not None and origin not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Request from another website refused.")

app = FastAPI(title="NullSage", dependencies=[Depends(only_own_page)])

# Also refuse outside domain names that were pointed at this computer (DNS rebinding).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

@app.get("/")
def serve_index():
    return FileResponse(Path(__file__).resolve().parent / "index.html")

# Load the model at startup
llm_backend.load()
assistant.warm_up()
print(f"Active backend: {llm_backend.get_backend()}")


@app.get("/model")
def model_info():
    return {"backend": llm_backend.get_backend(), "model": llm_backend.get_model_name()}

class Message(BaseModel):
    role: str
    content: str

class ChatHistoryRequest(BaseModel):
    messages: List[Message]
    use_rag: bool = True
    max_tokens: int = 500

@app.post("/chat")
def chat_endpoint(req: ChatHistoryRequest):
    history_dicts = [{"role": m.role, "content": m.content} for m in req.messages]
    answer = assistant.answer(history_dicts, req.use_rag, req.max_tokens)

    async def events():
        try:
            async for event in iterate_in_threadpool(answer):
                yield f"data: {json.dumps(event)}\n\n"
        finally:
            answer.close()  # Stop pressed or page closed: stop the model too, so the next question can start

    return StreamingResponse(events(), media_type="text/event-stream")

@app.get("/documents")
def documents():
    return list_documents()

@app.delete("/documents")
def remove_document(name: str):
    if not delete_document(name):
        raise HTTPException(status_code=404, detail="This document is not loaded any more.")
    return {"status": "success"}

@app.get("/source")
def source(name: str):
    """Full text of a document, manual or skill, for the page's source viewer."""
    text = read_document(name)
    if not text and name.endswith(" manual"):
        text = manuals.read_manual(name.removesuffix(" manual"))
    if not text and name.removesuffix(" skill") in skills.all_skills():
        text = skills.sheet(name.removesuffix(" skill"))
    if not text:
        raise HTTPException(status_code=404, detail="This source is not loaded any more.")
    return {"name": name, "text": text}

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    filename = file.filename
    content = await file.read()

    try:
        try:
            extracted_text = extract_text(filename, content)
        except ValueError:
            return {"status": "error", "message": f"Supported file types: {', '.join(SUPPORTED_EXTENSIONS)}."}

        chunk_count = ingest_raw_text(extracted_text, filename)

        if chunk_count == 0:
            return {"status": "warning", "message": f"'{filename}' was empty or had no readable text."}

        return {
            "status": "success",
            "message": f"Successfully ingested '{filename}' ({chunk_count} chunks)."
        }
    except Exception as e:
        return {"status": "error", "message": f"Ingestion failed: {str(e)}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
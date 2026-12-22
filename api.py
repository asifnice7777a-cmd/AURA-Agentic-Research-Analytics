from pathlib import Path
from uuid import uuid4
from io import BytesIO
import json
import pandas as pd
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage

from main import graph, WORKSPACE
from rag.user_documents import UPLOAD_DIR, index_pdf, delete_document

app = FastAPI(
    title="AURA API",
    description="API for AURA Research and Analytics",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WORKSPACE.mkdir(parents=True, exist_ok=True)

app.mount(
    "/api/charts",
    StaticFiles(directory=str(WORKSPACE)),
    name="charts",
)

workflow_lock = Lock()


class RunRequest(BaseModel):
    query: str = Field(min_length=1)
    mode: Literal["research", "data_analysis", "combined"]


@app.get("/health")
def health():
    return {"status": "ok", "service": "AURA API"}


@app.post("/api/runs")
def run_workflow(request: RunRequest):
    query = request.query.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty.",
        )

    mode_agents = {
        "research": ["research_agent"],
        "data_analysis": ["data_analyst"],
        "combined": ["research_agent", "data_analyst"],
    }

    initial_state = {
        "messages": [HumanMessage(content=query)],
        "user_query": query,
        "enabled_agents": mode_agents[request.mode],
        "plan": {},
        "current_step": 1,
        "replan_flag": False,
        "last_reason": "",
        "replan_attempts": {},
        "agent_query": "",
        "final_answer": "",
    }

    try:
        with workflow_lock:
            before = {
                path.name: path.stat().st_mtime_ns
                for path in WORKSPACE.glob("*.png")
            }

            result = graph.invoke(
                initial_state,
                config={"recursion_limit": 50},
            )

            charts = []
            for path in sorted(WORKSPACE.glob("*.png")):
                modified = path.stat().st_mtime_ns != before.get(path.name)
                if modified:
                    charts.append({
                        "name": path.stem,
                        "url": f"/api/charts/{path.name}",
                    })

        return {
            "status": "completed",
            "mode": request.mode,
            "result": result.get("final_answer", ""),
            "charts": charts,
        }

    except Exception as exc:
        print(f"[AURA API ERROR] {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="AURA workflow execution failed. Check the API terminal.",
        )


# ---------------------------------------------------------
# User file uploads
# ---------------------------------------------------------

FILE_REGISTRY = UPLOAD_DIR / "registry.json"
MAX_UPLOAD_SIZE = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".csv", ".xlsx"}


def read_file_registry():
    if not FILE_REGISTRY.exists():
        return {"files": [], "active_dataset_id": None}

    try:
        data = json.loads(FILE_REGISTRY.read_text())
        data.setdefault("files", [])
        data.setdefault("active_dataset_id", None)
        return data
    except (json.JSONDecodeError, OSError):
        raise HTTPException(
            status_code=500,
            detail="File registry could not be read.",
        )


def save_file_registry(data):
    FILE_REGISTRY.write_text(
        json.dumps(data, indent=2, ensure_ascii=False)
    )


@app.get("/api/files")
def list_uploaded_files():
    registry = read_file_registry()
    return {"files": registry["files"]}


@app.post("/api/files/upload")
async def upload_file(file: UploadFile = File(...)):
    original_name = (file.filename or "").replace("\\", "/").split("/")[-1]
    extension = Path(original_name).suffix.lower()

    if not original_name or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, CSV and XLSX files are supported.",
        )

    content = await file.read(MAX_UPLOAD_SIZE + 1)

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Maximum upload size is 25 MB.",
        )

    file_id = uuid4().hex
    stored_name = f"{file_id}{extension}"
    destination = UPLOAD_DIR / stored_name

    try:
        destination.write_bytes(content)

        if extension == ".pdf":
            result = index_pdf(
                file_path=destination,
                file_id=file_id,
                filename=original_name,
            )
            file_type = "pdf"
            status = "indexed"
            chunks = result["chunks"]
            pages = result["pages"]

        else:
            if extension == ".csv":
                dataframe = pd.read_csv(BytesIO(content))
            else:
                dataframe = pd.read_excel(BytesIO(content), engine="openpyxl")

            if dataframe.empty or len(dataframe.columns) == 0:
                raise ValueError("The uploaded dataset is empty.")

            dataframe.to_csv(WORKSPACE / "data.csv", index=False)

            file_type = extension[1:]
            status = "ready"
            chunks = 0
            pages = 0

        registry = read_file_registry()

        entry = {
            "id": file_id,
            "filename": original_name,
            "type": file_type,
            "status": status,
            "size": len(content),
            "chunks": chunks,
            "pages": pages,
        }

        registry["files"].append(entry)

        if file_type in {"csv", "xlsx"}:
            registry["active_dataset_id"] = file_id

        save_file_registry(registry)

        return {"status": "success", "file": entry}

    except Exception as exc:
        destination.unlink(missing_ok=True)

        if isinstance(exc, HTTPException):
            raise

        print(f"[AURA FILE UPLOAD ERROR] {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=400,
            detail=f"File processing failed: {str(exc)[:250]}",
        )


@app.delete("/api/files/{file_id}")
def remove_uploaded_file(file_id: str):
    registry = read_file_registry()

    entry = next(
        (item for item in registry["files"] if item["id"] == file_id),
        None,
    )

    if entry is None:
        raise HTTPException(status_code=404, detail="File not found.")

    if entry["type"] == "pdf":
        delete_document(file_id)

    stored_path = UPLOAD_DIR / f"{file_id}.{entry['type']}"
    stored_path.unlink(missing_ok=True)

    if registry.get("active_dataset_id") == file_id:
        (WORKSPACE / "data.csv").unlink(missing_ok=True)
        registry["active_dataset_id"] = None

    registry["files"] = [
        item for item in registry["files"] if item["id"] != file_id
    ]

    save_file_registry(registry)

    return {"status": "deleted", "file_id": file_id}


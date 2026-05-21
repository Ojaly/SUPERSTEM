import os
import uuid
import asyncio
import tempfile
from pathlib import Path
from typing import Dict

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import separator as sep

app = FastAPI(title="STEM Separator")

UPLOAD_DIR = Path(tempfile.gettempdir()) / "stem_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".mp3", ".wav"}

# job_id -> {"status": str, "stems": dict, "error": str}
jobs: Dict[str, dict] = {}


def _run_separation(job_id: str, input_path: str):
    jobs[job_id]["status"] = "processing"
    try:
        stems = sep.separate(input_path)
        jobs[job_id]["stems"] = stems
        jobs[job_id]["status"] = "done"
    except Exception as e:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"] = str(e)
    finally:
        try:
            os.remove(input_path)
        except OSError:
            pass


@app.post("/upload")
async def upload(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"対応フォーマット: MP3, WAV")

    job_id = str(uuid.uuid4())
    save_path = str(UPLOAD_DIR / f"{job_id}{ext}")

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    jobs[job_id] = {"status": "pending", "stems": {}, "error": ""}
    background_tasks.add_task(_run_separation, job_id, save_path)

    return {"job_id": job_id}


@app.get("/status/{job_id}")
def status(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="ジョブが見つかりません")
    job = jobs[job_id]
    result = {"status": job["status"]}
    if job["status"] == "done":
        result["stems"] = list(job["stems"].keys())
    if job["status"] == "error":
        result["error"] = job["error"]
    return result


@app.get("/download/{job_id}/{stem}")
def download(job_id: str, stem: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="ジョブが見つかりません")
    job = jobs[job_id]
    if job["status"] != "done":
        raise HTTPException(status_code=400, detail="処理が完了していません")
    if stem not in job["stems"]:
        raise HTTPException(status_code=404, detail=f"ステム '{stem}' が見つかりません")

    file_path = job["stems"][stem]
    if not Path(file_path).exists():
        raise HTTPException(status_code=404, detail="ファイルが見つかりません")

    return FileResponse(
        file_path,
        media_type="audio/wav",
        filename=f"{stem}.wav",
    )


app.mount("/", StaticFiles(directory="static", html=True), name="static")

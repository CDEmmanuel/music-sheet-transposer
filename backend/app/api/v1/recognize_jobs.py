"""Background recognition jobs with step-based progress (poll GET /recognize/jobs/{id})."""

import threading
import time
import uuid
from dataclasses import asdict

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.v1.recognize import get_recognition_service, logger
from app.music.recognition import progress
from app.music.recognition.profiles import InputQuality, RecognitionProfile
from app.music.recognition.service import MusicRecognitionService, RecognitionError

router = APIRouter()
_jobs: dict[str, dict] = {}
_lock = threading.Lock()
_MAX_JOBS, _TTL = 8, 3600  # same bounds as review sessions; state lives in RAM (single worker)


def _run(job: dict, service, contents, name, mime, profile, quality) -> None:
    def update(percent: int, label: str, index: int | None = None) -> None:
        job["percent"], job["step"] = max(job["percent"], percent), label
        if index is not None:
            job["step_index"] = max(job["step_index"], index)
    progress.set_reporter(update)
    try:
        job["result"] = service.recognize_result(contents, name, mime, profile, quality).response_payload()
        job.update(status="done", percent=100, step="Done", step_index=len(progress.AUDIVERIS_STEPS))
    except RecognitionError as error:
        if error.status_code >= 500:
            logger.error("recognize job failed: status=%s file=%r detail=%s", error.status_code, name, error)
        job.update(status="error", error={"status_code": error.status_code, "detail": str(error),
                                          "diagnostics": [asdict(i) for i in error.diagnostics]})
    except Exception:
        logger.exception("recognize job crashed")
        job.update(status="error", error={"status_code": 500, "detail": "Recognition failed unexpectedly.", "diagnostics": []})
    finally:
        job["finished"] = time.monotonic()
        progress.set_reporter(None)


@router.post("/recognize/jobs", status_code=202)
async def start_job(
    file: UploadFile = File(...),
    profile: RecognitionProfile | None = Form(None),
    input_quality: InputQuality | None = Form(None),
    service: MusicRecognitionService = Depends(get_recognition_service),
) -> dict:
    contents = bytearray()
    try:
        while chunk := await file.read(64 * 1024):
            contents.extend(chunk)
            if len(contents) > service.config.recognition_max_upload_bytes:
                raise HTTPException(413, "The uploaded file exceeds the size limit.")
    finally:
        await file.close()
    now = time.monotonic()
    with _lock:
        for key in [k for k, j in _jobs.items() if j.get("finished") and now - j["finished"] > _TTL]:
            del _jobs[key]
        if len(_jobs) >= _MAX_JOBS:
            raise HTTPException(503, "Recognition is busy. Try again shortly.")
        job = {"id": uuid.uuid4().hex, "status": "running", "percent": 1, "step": "Preparing image", "step_index": -1}
        _jobs[job["id"]] = job
    threading.Thread(target=_run, daemon=True, args=(
        job, service, bytes(contents), file.filename or "", file.content_type, profile, input_quality)).start()
    return {"id": job["id"]}


@router.get("/recognize/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Unknown or expired recognition job.")
    # step_index: 0-based current step, -1 before the first step, len(steps) when all are done.
    return {"steps": list(progress.AUDIVERIS_STEPS),
            **{k: job[k] for k in ("id", "status", "percent", "step", "step_index", "result", "error") if k in job}}

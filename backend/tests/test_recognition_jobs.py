import time

from fastapi.testclient import TestClient

from app.api.v1 import recognize_jobs
from app.api.v1.recognize import get_recognition_service
from app.main import app
from app.music.recognition import progress
from app.music.recognition.errors import RecognitionError


class FakeService:
    class config:
        recognition_max_upload_bytes = 1000

    def __init__(self, fail=False):
        self.fail = fail

    def recognize_result(self, contents, name, mime, profile, quality):
        progress.report(40, "Step 8/20: TEXTS", 7)
        if self.fail:
            raise RecognitionError("Recognition failed.", 502)

        class Result:
            def response_payload(self):
                return {"musicxml_base64": "eA=="}
        return Result()


def _poll(client, job_id):
    for _ in range(100):
        data = client.get(f"/api/v1/recognize/jobs/{job_id}").json()
        if data["status"] != "running":
            return data
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_job_reports_progress_and_result():
    for fail, status in ((False, "done"), (True, "error")):
        app.dependency_overrides[get_recognition_service] = lambda fail=fail: FakeService(fail)
        try:
            client = TestClient(app)
            job = client.post("/api/v1/recognize/jobs", files={"file": ("a.png", b"x", "image/png")})
            assert job.status_code == 202
            data = _poll(client, job.json()["id"])
            assert data["status"] == status
            assert data["percent"] == (100 if status == "done" else 40)
            assert data["step_index"] == (20 if status == "done" else 7)
            assert len(data["steps"]) == 20 and data["steps"][7] == "LEDGERS"
            assert (data["result"] if not fail else data["error"]["status_code"]) in ({"musicxml_base64": "eA=="}, 502)
        finally:
            app.dependency_overrides.clear()
    assert TestClient(app).get("/api/v1/recognize/jobs/nope").status_code == 404

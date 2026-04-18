import requests
import time

base_url = "http://localhost:8000"
timeout = 30
headers = {}
# No authentication required per PRD (known limitation: all endpoints public)

def test_job_management_api_returns_job_status_or_404():
    # First create a job by uploading a valid PDF file
    upload_url = f"{base_url}/api/upload"
    files = {"file": ("sample_engineering.pdf", b"%PDF-1.4 sample content", "application/pdf")}
    data = {"output_formats": "md,pdf"}
    try:
        upload_resp = requests.post(upload_url, files=files, data=data, timeout=timeout)
        assert upload_resp.status_code == 202, f"Upload failed, status code: {upload_resp.status_code}"
        upload_json = upload_resp.json()
        job_id = upload_json.get("job_id")
        assert job_id, "No job_id returned from upload"
        # Poll the job status until it's at least processing or timeout after some tries
        status_url = f"{base_url}/api/jobs/{job_id}/status"
        for _ in range(20):
            status_resp = requests.get(status_url, timeout=timeout)
            assert status_resp.status_code == 200, f"Job status fetch failed with status: {status_resp.status_code}"
            status_json = status_resp.json()
            # Validate required fields
            for field in ["job_id", "status", "filename", "total_pages", "completed_pages", "error", "output_formats"]:
                assert field in status_json, f"Missing field '{field}' in job status response"
            if status_json["status"] in {"processing", "completed", "error"}:
                break
            time.sleep(1)
        else:
            assert False, "Job status did not reach processing/completed/error state in time"

        # Test 404 for non-existent job_id
        invalid_status_url = f"{base_url}/api/jobs/00000000-0000-0000-0000-000000000000/status"
        invalid_resp = requests.get(invalid_status_url, timeout=timeout)
        assert invalid_resp.status_code == 404, f"Expected 404 for non-existent job_id, got {invalid_resp.status_code}"

    finally:
        # Clean up: delete the created job if the API supported it (not described in PRD), so skipping actual delete.
        # Alternatively, no delete endpoint is described, so skip delete.
        pass

test_job_management_api_returns_job_status_or_404()
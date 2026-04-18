import requests
import time

BASE_URL = "http://localhost:8000"
API_KEY = "sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}"
}

def test_job_management_api_returns_job_details_or_404():
    timeout = 30
    # Step 1: Create a new job by uploading a valid PDF file
    upload_url = f"{BASE_URL}/api/upload"
    files = {
        "file": ("sample_engineering.pdf", b"%PDF-1.4 fake pdf content", "application/pdf"),
    }
    data = {
        "output_formats": "md,pdf"
    }

    job_id = None
    try:
        # Upload file to create job
        r_upload = requests.post(upload_url, headers=HEADERS, files=files, data=data, timeout=timeout)
        assert r_upload.status_code == 202, f"Upload failed with status code {r_upload.status_code}"
        json_upload = r_upload.json()
        assert "job_id" in json_upload and json_upload["status"] == "pending"
        job_id = json_upload["job_id"]

        # Poll job status until completed or timeout
        status_url = f"{BASE_URL}/api/jobs/{job_id}/status"
        start_time = time.time()
        completed = False
        while time.time() - start_time < timeout:
            r_status = requests.get(status_url, headers=HEADERS, timeout=timeout)
            assert r_status.status_code == 200, f"Job status check failed with code {r_status.status_code}"
            status_json = r_status.json()
            if status_json.get("status") == "completed":
                completed = True
                break
            time.sleep(1)
        assert completed, "Job did not complete within the timeout period"

        # Step 2: GET /api/jobs/{job_id} should return 200 with full job details
        job_details_url = f"{BASE_URL}/api/jobs/{job_id}"
        r_job_details = requests.get(job_details_url, headers=HEADERS, timeout=timeout)
        assert r_job_details.status_code == 200, f"Job details request failed with {r_job_details.status_code}"
        job_details = r_job_details.json()
        # Check some expected fields in job details
        assert job_details.get("job_id") == job_id
        assert "filename" in job_details and isinstance(job_details["filename"], str)
        assert "created_at" in job_details
        assert "status" in job_details
        assert job_details["status"] == "completed"
        assert "output_formats" in job_details and isinstance(job_details["output_formats"], list)
        assert any(fmt in ["md", "pdf", "docx", "zip"] for fmt in job_details["output_formats"])

        # Step 3: GET /api/jobs/{nonexistent_job_id} returns 404
        invalid_job_id = "00000000-0000-0000-0000-000000000000"
        r_invalid = requests.get(f"{BASE_URL}/api/jobs/{invalid_job_id}", headers=HEADERS, timeout=timeout)
        assert r_invalid.status_code == 404, f"Expected 404 for non-existent job id, got {r_invalid.status_code}"
    finally:
        # Cleanup: delete job if API supports deletion (not specified in PRD so skipping)
        # No DELETE endpoint mentioned in PRD, so cannot delete job.
        pass

test_job_management_api_returns_job_details_or_404()
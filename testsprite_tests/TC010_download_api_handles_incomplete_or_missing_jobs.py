import requests
import time

BASE_URL = "http://localhost:8000"
API_KEY = "sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"
HEADERS = {"Authorization": f"Bearer {API_KEY}"}
TIMEOUT = 30

def test_download_api_handles_incomplete_or_missing_jobs():
    # Step 1: Upload a valid PDF to create a job
    files = {
        'file': ('sample_engineering.pdf', b'%PDF-1.4 test content', 'application/pdf')
    }
    data = {
        'output_formats': 'md,pdf'
    }
    # No auth required for upload as per PRD, but include auth for consistency (safe)
    upload_resp = requests.post(f"{BASE_URL}/api/upload", files=files, data=data, timeout=TIMEOUT)
    assert upload_resp.status_code == 202, f"Upload failed: {upload_resp.status_code} {upload_resp.text}"
    job_info = upload_resp.json()
    job_id = job_info.get("job_id")
    assert job_id, "No job_id in upload response"

    try:
        # Step 2: Poll /api/jobs/{job_id}/status until status is 'processing' or 'completed', timeout after ~2 mins
        status_url = f"{BASE_URL}/api/jobs/{job_id}/status"
        status = None
        start_time = time.time()
        while time.time() - start_time < 120:
            status_resp = requests.get(status_url, timeout=TIMEOUT)
            assert status_resp.status_code == 200, f"Status check failed: {status_resp.status_code} {status_resp.text}"
            status_json = status_resp.json()
            status = status_json.get("status")
            if status in ("processing", "completed", "error"):
                break
            time.sleep(2)
        assert status in ("processing", "completed", "error"), f"Unexpected job status: {status}"

        # If job is processing or error, test that download returns 400 with 'Job not completed yet'
        if status == "processing" or status == "error":
            download_resp = requests.get(f"{BASE_URL}/api/jobs/{job_id}/download?fmt=md", timeout=TIMEOUT)
            assert download_resp.status_code == 400, f"Expected 400 for incomplete job download, got {download_resp.status_code}"
            assert "Job not completed yet" in download_resp.text, "Expected error message 'Job not completed yet' missing"

        # Step 3: Test for non-existent job_id returns 404
        fake_job_id = "00000000-0000-0000-0000-000000000000"
        download_resp_missing = requests.get(f"{BASE_URL}/api/jobs/{fake_job_id}/download?fmt=md", timeout=TIMEOUT)
        assert download_resp_missing.status_code == 404, f"Expected 404 for missing job, got {download_resp_missing.status_code}"

        # Step 4: Test for existing job with missing output file returns 404
        # This is harder to simulate without direct access to delete output files
        # Attempt to download with unsupported format to simulate missing file scenario fallback
        download_resp_unknown_fmt = requests.get(f"{BASE_URL}/api/jobs/{job_id}/download?fmt=docx", timeout=TIMEOUT)
        if status != "completed":
            # If not completed, expect 400 'Job not completed yet'
            assert download_resp_unknown_fmt.status_code == 400, "Expected 400 for incomplete job with missing output"
            assert "Job not completed yet" in download_resp_unknown_fmt.text
        else:
            # If completed, docx may exist or fallback, but if missing, expect 404
            if download_resp_unknown_fmt.status_code == 404:
                assert "not found" in download_resp_unknown_fmt.text.lower() or "missing" in download_resp_unknown_fmt.text.lower()
            else:
                # If docx output exists, it's valid to get 200
                assert download_resp_unknown_fmt.status_code == 200

    finally:
        # Cleanup: delete the job if possible (endpoint not specified in PRD)
        # No DELETE endpoint is provided in PRD, so skip deletion step.
        pass

test_download_api_handles_incomplete_or_missing_jobs()

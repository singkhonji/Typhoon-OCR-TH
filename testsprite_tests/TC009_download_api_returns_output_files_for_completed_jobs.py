import requests
import time

BASE_URL = "http://localhost:8000"
API_KEY = "sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"
HEADERS = {"Authorization": f"Bearer {API_KEY}"}
TIMEOUT = 30
POLL_INTERVAL = 3


def test_download_api_returns_output_files_for_completed_jobs():
    upload_url = f"{BASE_URL}/api/upload"
    download_url_template = f"{BASE_URL}/api/jobs/{{job_id}}/download"
    test_file_path = "sample_engineering.pdf"
    output_formats_list = ["md", "pdf", "docx", "zip"]

    # Step 1: Upload a file with all formats to get a job_id
    with open(test_file_path, "rb") as f:
        files = {"file": (test_file_path, f, "application/pdf")}
        data = {"output_formats": ",".join(output_formats_list)}
        resp = requests.post(upload_url, files=files, data=data, timeout=TIMEOUT)
    assert resp.status_code == 202, f"Expected 202 on upload, got {resp.status_code}"
    upload_json = resp.json()
    job_id = upload_json.get("job_id")
    assert job_id, "No job_id returned from upload"

    try:
        # Step 2: Poll the job status until 'completed' or timeout after 5 mins
        status_url = f"{BASE_URL}/api/jobs/{job_id}/status"
        deadline = time.time() + 300
        status = None
        output_formats = None
        while time.time() < deadline:
            status_resp = requests.get(status_url, timeout=TIMEOUT)
            assert status_resp.status_code == 200, f"Expected 200 on status poll, got {status_resp.status_code}"
            status_json = status_resp.json()
            status = status_json.get("status")
            output_formats = status_json.get("output_formats", [])
            if status == "completed":
                break
            time.sleep(POLL_INTERVAL)
        else:
            raise AssertionError("Job did not reach 'completed' status in time")

        # Step 3: For each output format available and requested in upload, verify download endpoint response
        for fmt in output_formats_list:
            if fmt not in output_formats:
                continue  # Skip formats not available for this job

            params = {"fmt": fmt}
            download_url = download_url_template.format(job_id=job_id)
            dl_resp = requests.get(download_url, params=params, timeout=TIMEOUT)
            assert dl_resp.status_code == 200, f"Expected 200 on download for fmt={fmt}, got {dl_resp.status_code}"

            # Validate Content-Type based on format
            content_type = dl_resp.headers.get("Content-Type", "").lower()
            if fmt == "md":
                assert content_type.startswith("text/markdown") or content_type.startswith("text/plain"), \
                    f"Unexpected content type for md: {content_type}"
                assert dl_resp.content, "Empty content for md download"
            elif fmt == "pdf":
                assert content_type == "application/pdf", f"Unexpected content type for pdf: {content_type}"
                assert dl_resp.content.startswith(b"%PDF"), "Content does not appear to be a valid PDF file"
            elif fmt == "docx":
                # DOCX is a zip-based format
                assert content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document", \
                    f"Unexpected content type for docx: {content_type}"
                assert dl_resp.content[:2] == b"PK", "Content does not appear to be a valid DOCX file"
            elif fmt == "zip":
                assert content_type == "application/zip", f"Unexpected content type for zip: {content_type}"
                assert dl_resp.content[:2] == b"PK", "Content does not appear to be a valid ZIP file"
            else:
                raise AssertionError(f"Unexpected format tested: {fmt}")

    finally:
        # Cleanup: delete job if such endpoint existed (not described in PRD, so skipping)
        pass


test_download_api_returns_output_files_for_completed_jobs()
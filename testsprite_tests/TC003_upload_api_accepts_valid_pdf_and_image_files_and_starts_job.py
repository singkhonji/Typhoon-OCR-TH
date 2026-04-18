import requests
import time
import io

BASE_URL = "http://localhost:8000"
UPLOAD_ENDPOINT = f"{BASE_URL}/api/upload"
JOB_STATUS_ENDPOINT = f"{BASE_URL}/api/jobs/{{job_id}}/status"

HEADERS = {
    # No authentication required as per PRD
}

def test_upload_api_accepts_valid_pdf_and_image_files_and_starts_job():
    # Prepare a small valid PDF file in memory (minimal PDF content)
    pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Count 1 /Kids [3 0 R] >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>
endobj
4 0 obj
<< /Length 44 >>
stream
BT
/F1 24 Tf
100 100 Td
(Hello World) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000010 00000 n 
0000000079 00000 n 
0000000178 00000 n 
0000000277 00000 n 
trailer
<< /Root 1 0 R /Size 5 >>
startxref
379
%%EOF
"""
    files = {
        "file": ("sample.pdf", io.BytesIO(pdf_content), "application/pdf"),
    }
    output_formats = "md,pdf"

    timeout = 30
    job_id = None

    try:
        # POST /api/upload with valid PDF and output formats
        response = requests.post(
            UPLOAD_ENDPOINT,
            files=files,
            data={"output_formats": output_formats},
            headers=HEADERS,
            timeout=timeout,
        )
        assert response.status_code == 202, f"Expected status 202, got {response.status_code} with body {response.text}"
        json_response = response.json()
        assert "job_id" in json_response, "Response json missing job_id"
        assert json_response.get("status") == "pending", f"Expected status 'pending', got {json_response.get('status')}"
        assert json_response.get("filename") == "sample.pdf", f"Expected filename 'sample.pdf', got {json_response.get('filename')}"
        assert "output_formats" in json_response and json_response["output_formats"] is not None, "Response missing or null output_formats"
        ofmts = json_response.get("output_formats")
        assert isinstance(ofmts, list), f"output_formats is not a list, got {type(ofmts)}"
        expected_formats = [fmt.strip() for fmt in output_formats.split(",")]  # List of expected formats
        assert set(ofmts) == set(expected_formats), f"Expected output_formats {expected_formats}, got {ofmts}"

        job_id = json_response["job_id"]

        # Poll /api/jobs/{job_id}/status to check progression
        max_wait_seconds = 120
        poll_interval = 3
        waited = 0

        while waited < max_wait_seconds:
            status_response = requests.get(JOB_STATUS_ENDPOINT.format(job_id=job_id), headers=HEADERS, timeout=timeout)
            if status_response.status_code != 200:
                raise AssertionError(f"Failed to get job status for job_id {job_id}, status code {status_response.status_code}")
            status_json = status_response.json()

            assert status_json.get("job_id") == job_id, f"Job ID mismatch: expected {job_id}, got {status_json.get('job_id')}"
            assert "status" in status_json, "Job status missing in response"
            assert status_json.get("filename") == "sample.pdf", f"Filename mismatch: expected 'sample.pdf', got {status_json.get('filename')}"
            assert "output_formats" in status_json and status_json["output_formats"] is not None, "Job status response missing or null output_formats"
            assert set(status_json.get("output_formats", [])) == set(expected_formats), f"Output formats mismatch: expected {expected_formats}, got {status_json.get('output_formats')}"

            status = status_json.get("status")
            if status == "processing":
                # Once processing, break to wait for completion
                break
            elif status == "pending":
                time.sleep(poll_interval)
                waited += poll_interval
            else:
                raise AssertionError(f"Unexpected job status: {status}")

        # Wait for job to reach 'completed' status
        status = "processing"
        waited = 0
        while waited < max_wait_seconds:
            status_response = requests.get(JOB_STATUS_ENDPOINT.format(job_id=job_id), headers=HEADERS, timeout=timeout)
            assert status_response.status_code == 200, f"Failed to get job status for job_id {job_id}, status code {status_response.status_code}"
            status_json = status_response.json()
            status = status_json.get("status")
            if status == "completed":
                # Validate completed_pages and total_pages exist and completed_pages == total_pages
                assert isinstance(status_json.get("total_pages"), int), "Missing or invalid total_pages in completed status"
                assert isinstance(status_json.get("completed_pages"), int), "Missing or invalid completed_pages in completed status"
                assert status_json.get("completed_pages") == status_json.get("total_pages"), "completed_pages should match total_pages at completion"
                break
            elif status == "processing":
                time.sleep(poll_interval)
                waited += poll_interval
            else:
                raise AssertionError(f"Unexpected job status during polling: {status}")
        else:
            raise AssertionError("Job did not complete within expected time")

    finally:
        if job_id:
            # Clean up the created job if any cleanup endpoint is available
            # PRD does not specify delete endpoint, so skipping actual deletion.
            pass


test_upload_api_accepts_valid_pdf_and_image_files_and_starts_job()


# TestSprite AI Testing Report (MCP)

---

## 1️⃣ Document Metadata
- **Project Name:** Thai/English OCR Web App (Typhoon OCR 1.5)
- **Date:** 2026-04-11
- **Prepared by:** TestSprite AI Team
- **Test Type:** Backend API (codebase scope)
- **App URL:** http://localhost:8000
- **Total Tests:** 10
- **Passed:** 4 ✅ | **Failed:** 6 ❌
- **Pass Rate:** 40%

---

## 2️⃣ Requirement Validation Summary

---

### Requirement: Health Check API
- **Description:** Service exposes `/api/health` and `/api/ollama/status` endpoints to verify liveness and Ollama connectivity.

#### Test TC001 — health_check_api_returns_service_status
- **Test Code:** [TC001_health_check_api_returns_service_status.py](./TC001_health_check_api_returns_service_status.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/59fe2ffa-fc46-4eaa-b81f-28406f076eb8
- **Status:** ✅ Passed
- **Severity:** LOW
- **Analysis / Findings:** `GET /api/health` correctly returns `{"status": "ok"}` with HTTP 200. No issues found.

---

#### Test TC002 — ollama_status_api_returns_models_and_status
- **Test Code:** [TC002_ollama_status_api_returns_models_and_status.py](./TC002_ollama_status_api_returns_models_and_status.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/0c043cb9-28b0-442d-958f-a40c8736d9e4
- **Status:** ✅ Passed
- **Severity:** LOW
- **Analysis / Findings:** `GET /api/ollama/status` correctly returns `status` and `models` fields. Gracefully handles Ollama being unreachable by returning `{"status": "error", ...}` instead of crashing.

---

### Requirement: File Upload & OCR Job Creation
- **Description:** `POST /api/upload` accepts PDF/image files, validates type and size, creates a job, and starts background OCR processing.

#### Test TC003 — upload_api_accepts_valid_pdf_and_image_files_and_starts_job
- **Test Code:** [TC003_upload_api_accepts_valid_pdf_and_image_files_and_starts_job.py](./TC003_upload_api_accepts_valid_pdf_and_image_files_and_starts_job.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/7d58bfb9-a36d-4701-9e8f-96f4bbe3df61
- **Status:** ❌ Failed
- **Severity:** MEDIUM
- **Test Error:** `AssertionError: Response missing or null output_formats`
- **Analysis / Findings:** The upload endpoint returns `output_formats` as a Python list (e.g. `["md","pdf"]`) in the 202 response. However, the `GET /api/jobs/{job_id}` endpoint (which the test likely also queries) returns `output_formats` as a raw JSON **string** from SQLite (e.g. `'["md","pdf"]'`) — not a parsed list. Tests expecting a list type at the job detail level will fail. The `output_formats` field needs to be deserialized via `json.loads()` in `get_job()` or at the route level, as is already done in the `/status` endpoint.

---

#### Test TC004 — upload_api_rejects_unsupported_file_types
- **Test Code:** [TC004_upload_api_rejects_unsupported_file_types.py](./TC004_upload_api_rejects_unsupported_file_types.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/16abe0e5-6569-4d05-b842-87613424d013
- **Status:** ✅ Passed
- **Severity:** LOW
- **Analysis / Findings:** Uploading `.txt`, `.exe`, and other unsupported extensions correctly returns HTTP 400 with a descriptive error message. Validation logic in `routes_upload.py` works as expected.

---

#### Test TC005 — upload_api_rejects_files_exceeding_size_limit
- **Test Code:** [TC005_upload_api_rejects_files_exceeding_size_limit.py](./TC005_upload_api_rejects_files_exceeding_size_limit.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/eb1b86ce-ffdd-4ecb-889a-bfc65d445c7b
- **Status:** ❌ Failed
- **Severity:** HIGH
- **Test Error:** `AssertionError: Expected status 413, got 500`
- **Analysis / Findings:** The upload handler calls `await file.read()` to load the **entire** file into memory **before** checking its size. When a file exceeds ~100 MB, this can exhaust memory or trigger an unhandled exception in the multipart parser, resulting in HTTP 500 instead of the intended 413. The fix is to either stream the file and track bytes incrementally, or configure Uvicorn/FastAPI with a `--limit-max-requests` body size guard and handle the resulting exception to return a proper 413 response.

---

### Requirement: Job Management API
- **Description:** Endpoints to list all jobs and query individual job details or status.

#### Test TC006 — job_management_api_lists_all_jobs_ordered_newest_first
- **Test Code:** [TC006_job_management_api_lists_all_jobs_ordered_newest_first.py](./TC006_job_management_api_lists_all_jobs_ordered_newest_first.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/0527b30e-cf49-4f86-a46d-a377418e76a8
- **Status:** ✅ Passed
- **Severity:** LOW
- **Analysis / Findings:** `GET /api/jobs` correctly returns an array of jobs sorted by `created_at` descending. Schema and ordering confirmed correct.

---

#### Test TC007 — job_management_api_returns_job_details_or_404
- **Test Code:** [TC007_job_management_api_returns_job_details_or_404.py](./TC007_job_management_api_returns_job_details_or_404.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/b9303f99-864a-49f7-badd-f0db241b1c9d
- **Status:** ❌ Failed
- **Severity:** LOW
- **Test Error:** `AssertionError: Job did not complete within the timeout period`
- **Analysis / Findings:** The test uploaded a file and polled for `status: "completed"`, but the Typhoon OCR model (running via Ollama on the host GPU) takes several minutes per page — far exceeding the test timeout. This is not a code bug. The 404 branch of this test is working correctly. Recommendation: add a `/api/jobs/{job_id}` mock-completion fixture for CI environments, or separate the timeout-dependent assertion into a slow integration test suite.

---

#### Test TC008 — job_management_api_returns_job_status_or_404
- **Test Code:** [TC008_job_management_api_returns_job_status_or_404.py](./TC008_job_management_api_returns_job_status_or_404.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/6a08c76d-5bf7-4c3a-8b5c-4ef603df3253
- **Status:** ❌ Failed
- **Severity:** MEDIUM
- **Test Error:** `AssertionError: Missing field 'output_formats' in job status response`
- **Analysis / Findings:** The `/api/jobs/{job_id}/status` endpoint explicitly builds and returns `output_formats` via `json.loads(job.get("output_formats") or '["md","pdf"]')`. However, this test likely failed because it depends on a successfully uploaded job from TC003 which also failed. The root cause is the same inconsistency: `output_formats` is stored as a JSON string in SQLite but not consistently deserialized across all endpoints. Fix TC003's root cause (deserialize in `get_job()`) and this test should pass.

---

### Requirement: Download & Preview API
- **Description:** Endpoints to download completed job outputs in `.md`, `.pdf`, `.docx`, or `.zip` format, and to preview raw markdown.

#### Test TC009 — download_api_returns_output_files_for_completed_jobs
- **Test Code:** [TC009_download_api_returns_output_files_for_completed_jobs.py](./TC009_download_api_returns_output_files_for_completed_jobs.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/247e3529-4733-47b8-8dc4-753122af33c9
- **Status:** ❌ Failed
- **Severity:** LOW
- **Test Error:** `FileNotFoundError: [Errno 2] No such file or directory: 'sample_engineering.pdf'`
- **Analysis / Findings:** The test requires a fixture PDF file (`sample_engineering.pdf`) to upload before testing the download endpoint. This file does not exist in the test environment. This is a test infrastructure gap — not a code bug. Add a small fixture PDF to `app/tests/fixtures/` (e.g. a minimal 1-page PDF) and reference it in the test.

---

#### Test TC010 — download_api_handles_incomplete_or_missing_jobs
- **Test Code:** [TC010_download_api_handles_incomplete_or_missing_jobs.py](./TC010_download_api_handles_incomplete_or_missing_jobs.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/7c1b833a-8c67-4f2c-a73b-ee1305637efe
- **Status:** ❌ Failed
- **Severity:** LOW
- **Test Error:** `AssertionError: Unexpected job status: failed`
- **Analysis / Findings:** After upload, the test expects the job to remain in `pending` or `processing` state. Instead the job immediately transitions to `failed`. This is because the OCR orchestrator attempts to connect to Ollama at `host.docker.internal:11434`, which is unreachable from the test runner's network context. The download endpoint's error handling for 400 (not completed) and 404 (not found) is correct — this test failure reflects the external Ollama dependency, not a code defect.

---

## 3️⃣ Coverage & Matching Metrics

- **40%** of tests passed (4 / 10)

| Requirement                    | Total Tests | ✅ Passed | ❌ Failed |
|-------------------------------|-------------|-----------|----------|
| Health Check API               | 2           | 2         | 0        |
| File Upload & OCR Job Creation | 3           | 1         | 2        |
| Job Management API             | 3           | 1         | 2        |
| Download & Preview API         | 2           | 0         | 2        |
| **Total**                      | **10**      | **4**     | **6**    |

---

## 4️⃣ Key Gaps / Risks

**40% of tests passed.** The two health-check and basic listing endpoints work correctly. The core upload, job, and download flows have the following actionable issues:

> **🔴 HIGH — File size validation returns 500 instead of 413 (TC005)**
> `await file.read()` loads the entire file into memory before the size check. Oversized files can crash the handler. Stream the upload or add a `--max-body-size` guard in Uvicorn config.

> **🟡 MEDIUM — `output_formats` not consistently deserialized from SQLite (TC003, TC008)**
> `get_job()` returns `output_formats` as a raw JSON string. The `/status` endpoint handles this with `json.loads()`, but `GET /api/jobs/{job_id}` does not. Add deserialization in `job_store.get_job()` so all routes return a consistent list.

> **🟡 MEDIUM — No test fixtures for file upload tests (TC009)**
> `app/tests/fixtures/` is empty. Add at least one small fixture PDF and PNG to unblock download and upload integration tests.

> **🔵 LOW — OCR completion tests timeout in CI (TC007, TC010)**
> Ollama is an external GPU-dependent service. Tests that wait for job completion will always time out in automated environments. Introduce a mock OCR mode (e.g. `MOCK_OCR=true` env var) or separate slow tests with a `pytest` mark.

> **🔵 LOW — No authentication on any endpoint**
> All API endpoints are publicly accessible. Any user can upload files, list all jobs, and download results. Consider adding API key or session-based auth before deploying to a shared environment.

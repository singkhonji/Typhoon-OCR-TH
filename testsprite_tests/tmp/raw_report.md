
# TestSprite AI Testing Report(MCP)

---

## 1️⃣ Document Metadata
- **Project Name:** Project
- **Date:** 2026-04-11
- **Prepared by:** TestSprite AI Team

---

## 2️⃣ Requirement Validation Summary

#### Test TC001 health_check_api_returns_service_status
- **Test Code:** [TC001_health_check_api_returns_service_status.py](./TC001_health_check_api_returns_service_status.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/59fe2ffa-fc46-4eaa-b81f-28406f076eb8
- **Status:** ✅ Passed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC002 ollama_status_api_returns_models_and_status
- **Test Code:** [TC002_ollama_status_api_returns_models_and_status.py](./TC002_ollama_status_api_returns_models_and_status.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/0c043cb9-28b0-442d-958f-a40c8736d9e4
- **Status:** ✅ Passed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC003 upload_api_accepts_valid_pdf_and_image_files_and_starts_job
- **Test Code:** [TC003_upload_api_accepts_valid_pdf_and_image_files_and_starts_job.py](./TC003_upload_api_accepts_valid_pdf_and_image_files_and_starts_job.py)
- **Test Error:** Traceback (most recent call last):
  File "/var/task/handler.py", line 258, in run_with_retry
    exec(code, exec_env)
  File "<string>", line 134, in <module>
  File "<string>", line 70, in test_upload_api_accepts_valid_pdf_and_image_files_and_starts_job
AssertionError: Response missing or null output_formats

- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/7d58bfb9-a36d-4701-9e8f-96f4bbe3df61
- **Status:** ❌ Failed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC004 upload_api_rejects_unsupported_file_types
- **Test Code:** [TC004_upload_api_rejects_unsupported_file_types.py](./TC004_upload_api_rejects_unsupported_file_types.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/16abe0e5-6569-4d05-b842-87613424d013
- **Status:** ✅ Passed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC005 upload_api_rejects_files_exceeding_size_limit
- **Test Code:** [TC005_upload_api_rejects_files_exceeding_size_limit.py](./TC005_upload_api_rejects_files_exceeding_size_limit.py)
- **Test Error:** Traceback (most recent call last):
  File "/var/task/handler.py", line 258, in run_with_retry
    exec(code, exec_env)
  File "<string>", line 48, in <module>
  File "<string>", line 34, in test_upload_api_rejects_files_exceeding_size_limit
AssertionError: Expected status 413, got 500

- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/eb1b86ce-ffdd-4ecb-889a-bfc65d445c7b
- **Status:** ❌ Failed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC006 job_management_api_lists_all_jobs_ordered_newest_first
- **Test Code:** [TC006_job_management_api_lists_all_jobs_ordered_newest_first.py](./TC006_job_management_api_lists_all_jobs_ordered_newest_first.py)
- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/0527b30e-cf49-4f86-a46d-a377418e76a8
- **Status:** ✅ Passed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC007 job_management_api_returns_job_details_or_404
- **Test Code:** [TC007_job_management_api_returns_job_details_or_404.py](./TC007_job_management_api_returns_job_details_or_404.py)
- **Test Error:** Traceback (most recent call last):
  File "/var/task/handler.py", line 258, in run_with_retry
    exec(code, exec_env)
  File "<string>", line 68, in <module>
  File "<string>", line 43, in test_job_management_api_returns_job_details_or_404
AssertionError: Job did not complete within the timeout period

- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/b9303f99-864a-49f7-badd-f0db241b1c9d
- **Status:** ❌ Failed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC008 job_management_api_returns_job_status_or_404
- **Test Code:** [TC008_job_management_api_returns_job_status_or_404.py](./TC008_job_management_api_returns_job_status_or_404.py)
- **Test Error:** Traceback (most recent call last):
  File "/var/task/handler.py", line 258, in run_with_retry
    exec(code, exec_env)
  File "<string>", line 45, in <module>
  File "<string>", line 28, in test_job_management_api_returns_job_status_or_404
AssertionError: Missing field 'output_formats' in job status response

- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/6a08c76d-5bf7-4c3a-8b5c-4ef603df3253
- **Status:** ❌ Failed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC009 download_api_returns_output_files_for_completed_jobs
- **Test Code:** [TC009_download_api_returns_output_files_for_completed_jobs.py](./TC009_download_api_returns_output_files_for_completed_jobs.py)
- **Test Error:** Traceback (most recent call last):
  File "/var/task/handler.py", line 258, in run_with_retry
    exec(code, exec_env)
  File "<string>", line 80, in <module>
  File "<string>", line 18, in test_download_api_returns_output_files_for_completed_jobs
FileNotFoundError: [Errno 2] No such file or directory: 'sample_engineering.pdf'

- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/247e3529-4733-47b8-8dc4-753122af33c9
- **Status:** ❌ Failed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---

#### Test TC010 download_api_handles_incomplete_or_missing_jobs
- **Test Code:** [TC010_download_api_handles_incomplete_or_missing_jobs.py](./TC010_download_api_handles_incomplete_or_missing_jobs.py)
- **Test Error:** Traceback (most recent call last):
  File "/var/task/handler.py", line 258, in run_with_retry
    exec(code, exec_env)
  File "<string>", line 71, in <module>
  File "<string>", line 37, in test_download_api_handles_incomplete_or_missing_jobs
AssertionError: Unexpected job status: failed

- **Test Visualization and Result:** https://www.testsprite.com/dashboard/mcp/tests/e3cad2ad-d7bd-4ee4-9e87-4baed38a2d24/7c1b833a-8c67-4f2c-a73b-ee1305637efe
- **Status:** ❌ Failed
- **Analysis / Findings:** {{TODO:AI_ANALYSIS}}.
---


## 3️⃣ Coverage & Matching Metrics

- **40.00** of tests passed

| Requirement        | Total Tests | ✅ Passed | ❌ Failed  |
|--------------------|-------------|-----------|------------|
| ...                | ...         | ...       | ...        |
---


## 4️⃣ Key Gaps / Risks
{AI_GNERATED_KET_GAPS_AND_RISKS}
---
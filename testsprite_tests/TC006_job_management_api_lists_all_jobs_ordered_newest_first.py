import requests
from requests.exceptions import RequestException

BASE_URL = "http://localhost:8000"
API_KEY = "sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"
HEADERS = {
    "Authorization": f"Bearer {API_KEY}"
}
TIMEOUT = 30


def test_job_management_api_lists_all_jobs_ordered_newest_first():
    try:
        response = requests.get(f"{BASE_URL}/api/jobs", headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        jobs = response.json()
        assert isinstance(jobs, list), "Response is not a list"

        # If jobs list has 0 or 1 element, ordering check is trivial
        if len(jobs) > 1:
            # Check that each job has a 'created_at' or similar timestamp for ordering validation
            # The PRD did not specify exact job schema fields, so try common field names
            # If missing, skip ordering check (fail accordingly)
            # Use created_at or fallback to a timestamp or date field
            # According to PRD, job details include created_at and finished_at
            created_times = []
            for job in jobs:
                created_at = job.get("created_at")
                # If created_at is a string timestamp, parse it; else fail test
                assert created_at is not None, "Job metadata missing 'created_at' field"
                created_times.append(created_at)

            # Parse and convert to comparable form
            from dateutil import parser
            created_times_parsed = [parser.isoparse(ts) for ts in created_times]

            # Check descending order: newest first
            for earlier, later in zip(created_times_parsed, created_times_parsed[1:]):
                assert earlier >= later, "Jobs are not ordered by creation time descending"
    except RequestException as e:
        assert False, f"Request failed: {e}"
    except ValueError as e:
        assert False, f"Invalid JSON response: {e}"


test_job_management_api_lists_all_jobs_ordered_newest_first()
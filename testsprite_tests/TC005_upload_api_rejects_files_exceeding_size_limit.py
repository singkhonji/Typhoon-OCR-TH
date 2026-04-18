import requests

BASE_URL = "http://localhost:8000"
UPLOAD_ENDPOINT = f"{BASE_URL}/api/upload"
API_KEY = "sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"
TIMEOUT = 30

def test_upload_api_rejects_files_exceeding_size_limit():
    headers = {
        "Authorization": f"Bearer {API_KEY}"
    }

    # Create a dummy file > 100MB in memory (e.g., 101MB)
    size_in_bytes = 101 * 1024 * 1024
    large_content = b"x" * size_in_bytes
    files = {
        "file": ("huge_file.pdf", large_content, "application/pdf"),
    }
    data = {
        "output_formats": "md,pdf"
    }

    try:
        response = requests.post(
            UPLOAD_ENDPOINT,
            headers=headers,
            files=files,
            data=data,
            timeout=TIMEOUT
        )
    except requests.RequestException as e:
        assert False, f"Request failed: {e}"

    assert response.status_code == 413, f"Expected status 413, got {response.status_code}"
    # Response content should include an error message indicating file too large
    try:
        resp_json = response.json()
        # Some APIs send error detail in json
        error_msg = resp_json.get("detail") or resp_json.get("error") or resp_json.get("message") or ""
        assert "file too large" in error_msg.lower() or "100mb" in error_msg.lower() or "limit" in error_msg.lower(), \
            f"Error message does not indicate file too large: {error_msg}"
    except ValueError:
        # If no JSON, verify the raw text message roughly
        text = response.text.lower()
        assert "file too large" in text or "100mb" in text or "limit" in text, \
            f"Response does not indicate file too large: {response.text}"

test_upload_api_rejects_files_exceeding_size_limit()
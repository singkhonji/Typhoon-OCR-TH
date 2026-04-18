import requests

def test_upload_api_rejects_unsupported_file_types():
    url = "http://localhost:8000/api/upload"
    headers = {
        # No auth required based on PRD and known limitations
    }
    files = {
        'file': ('bad_file.txt', b'This is a test file with unsupported extension.', 'text/plain')
    }
    data = {
        # No output_formats specified as we want to test unsupported file type rejection
    }
    try:
        response = requests.post(url, files=files, data=data, headers=headers, timeout=30)
    except requests.RequestException as e:
        assert False, f"Request failed: {e}"

    assert response.status_code == 400, f"Expected status code 400 but got {response.status_code}"
    # The error message should indicate unsupported file type or invalid format
    try:
        response_text = response.text.lower()
    except Exception:
        response_text = ""
    expected_msgs = [
        "unsupported file type",
        "invalid format",
    ]
    assert any(msg in response_text for msg in expected_msgs), f"Response message does not indicate unsupported file type or invalid format: {response.text}"

test_upload_api_rejects_unsupported_file_types()
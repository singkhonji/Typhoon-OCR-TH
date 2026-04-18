import requests

BASE_URL = "http://localhost:8000"
TIMEOUT = 30

def test_ollama_status_api_returns_models_and_status():
    url = f"{BASE_URL}/api/ollama/status"
    headers = {
        "Authorization": "Bearer sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"
    }

    try:
        response = requests.get(url, headers=headers, timeout=TIMEOUT)
    except requests.RequestException as e:
        # If request fails (e.g., connection error), cannot get response to assert
        raise AssertionError(f"Request to {url} failed: {e}")

    assert response.status_code == 200, f"Expected HTTP 200 but got {response.status_code}"

    try:
        json_data = response.json()
    except ValueError:
        raise AssertionError("Response is not valid JSON")

    status = json_data.get("status")
    assert status in ("ok", "error"), f"Unexpected status value: {status}"

    if status == "ok":
        models = json_data.get("models")
        assert isinstance(models, list), "Field 'models' is not a list"
        # Each model should be string
        assert all(isinstance(m, str) for m in models), "One or more models are not strings"
    else:  # status == "error"
        models = json_data.get("models")
        detail = json_data.get("detail")
        assert isinstance(models, list), "Field 'models' is not a list when status is error"
        assert models == [], f"Expected empty models list when status is error, got: {models}"
        assert isinstance(detail, str) and len(detail) > 0, "Field 'detail' missing or empty when status is error"

test_ollama_status_api_returns_models_and_status()
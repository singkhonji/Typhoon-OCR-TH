import requests

def test_health_check_api_returns_service_status():
    base_url = "http://localhost:8000"
    endpoint = "/api/health"
    url = base_url + endpoint
    headers = {
        "Authorization": "Bearer sk-user-rytk67MnFO-OJifgfameVbiDAPRU1zFLzH8apKqH4vRIqMIC2HwfjWKDPGu89wDsoanX12hHfQAGSc7IujPtxUIln_BEKoWV-_zhuRV-v8JuqoixNeiHQUW_vxv-6UzyYa0"
    }
    try:
        response = requests.get(url, headers=headers, timeout=30)
        assert response.status_code == 200, f"Expected status code 200, got {response.status_code}"
        json_data = response.json()
        assert isinstance(json_data, dict), "Response is not a JSON object"
        assert json_data.get("status") == "ok", f"Expected status 'ok', got {json_data.get('status')}"
    except requests.RequestException as e:
        assert False, f"Request failed: {str(e)}"

test_health_check_api_returns_service_status()
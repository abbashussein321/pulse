import requests
import json

CONFIG_FILE = "sites.json"


def load_sites():
    with open(CONFIG_FILE) as f:
        return json.load(f)["sites"]


def check_site(site):
    name = site["name"]
    url = site["url"]
    try:
        response = requests.get(url, timeout=10)
        response_ms = int(response.elapsed.total_seconds() * 1000)
        is_up = response.status_code < 400
        return {
            "name": name,
            "status_code": response.status_code,
            "response_ms": response_ms,
            "is_up": is_up,
            "error": None,
        }
    except requests.exceptions.RequestException as e:
        return {
            "name": name,
            "status_code": None,
            "response_ms": None,
            "is_up": False,
            "error": str(e)[:60],
        }


def main():
    for site in load_sites():
        result = check_site(site)
        if result["is_up"]:
            print(f"UP   {result['name']:12} {result['status_code']}  {result['response_ms']}ms")
        else:
            reason = result["error"] or f"HTTP {result['status_code']}"
            print(f"DOWN {result['name']:12} {reason}")


if __name__ == "__main__":
    main()

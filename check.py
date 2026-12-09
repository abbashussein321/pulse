import requests 

url = "https://www.this-site-does-not-exist.co.uk"

try:
    response = requests.get(url, timeout=10)
    print(f"{url} returned status {response.status_code}")
except requests.exceptions.Request.Exception as e:
    print(f"{url} FAILED: {e}")




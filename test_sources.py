from curl_cffi import requests
from bs4 import BeautifulSoup

headers = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

# Test 1: Croma via TLS Impersonation
croma_url = "https://www.croma.com/apple-iphone-17-pro-max-256gb-silver-/p/317432"
r1 = requests.get(croma_url, impersonate="chrome", headers=headers, timeout=20)
print("Croma Status:", r1.status_code)
soup1 = BeautifulSoup(r1.text, "html.parser")
print("Croma Title:", soup1.title.string.strip() if soup1.title else "No Title")

# Test 2: Vijay Sales (Strong competitor to Reliance Digital)
vs_url = "https://www.vijaysales.com/p/P232325/232325/apple-iphone-16-128gb-black"
r2 = requests.get(vs_url, impersonate="chrome", headers=headers, timeout=20)
print("\nVijay Sales Status:", r2.status_code)
soup2 = BeautifulSoup(r2.text, "html.parser")
print("Vijay Sales Title:", soup2.title.string.strip() if soup2.title else "No Title")
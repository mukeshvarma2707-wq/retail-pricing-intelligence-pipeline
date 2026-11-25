import re
from curl_cffi import requests
from bs4 import BeautifulSoup

url = "https://www.croma.com/apple-iphone-17-pro-max-256gb-silver-/p/317432"
headers = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

resp = requests.get(url, impersonate="chrome", headers=headers, timeout=20)
soup = BeautifulSoup(resp.text, "html.parser")

print("Total HTML length:", len(resp.text))

# Check if price numbers appear anywhere in the raw HTML / script tags
matches = re.findall(r'.{0,60}(?:140990|1,40,990|149900|1,49,900|sellingPrice|mrp|allchannels).{0,60}', resp.text, re.IGNORECASE)
print(f"Found {len(matches)} matching snippets:")
for m in matches[:10]:
    print(" ->", m.strip())
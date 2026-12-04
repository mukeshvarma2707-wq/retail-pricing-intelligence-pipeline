import json
import random
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from curl_cffi import requests
from rapidfuzz import fuzz

CATALOG_PATH = Path("ingestion/config/sku_catalog.json")

# Seed queries across high-parity electronics & appliance categories
DISCOVERY_QUERIES = [
    {"query": "iphone 17", "category": "Smartphone", "brand": "Apple"},
    {"query": "samsung galaxy s25", "category": "Smartphone", "brand": "Samsung"},
    {"query": "oneplus nord", "category": "Smartphone", "brand": "OnePlus"},
    {"query": "hp victus rtx", "category": "Laptop", "brand": "HP"},
    {"query": "lenovo loq gaming laptop", "category": "Laptop", "brand": "Lenovo"},
    {"query": "samsung 55 inch 4k tv", "category": "Television", "brand": "Samsung"},
    {"query": "lg 1.5 ton 5 star split ac", "category": "Home Appliance", "brand": "LG"},
    {"query": "bosch front load washing machine", "category": "Home Appliance", "brand": "Bosch"},
]

STOP_WORDS = {
    "IPHONE", "SAMSUNG", "GALAXY", "ONEPLUS", "VICTUS", "LENOVO", "BOSCH",
    "CONVERTIBLE", "AUTOMATIC", "INVERTER", "DISPLAY", "GAMING", "LAPTOP",
    "WINDOWS", "OFFICE", "GRAPHICS", "GEFORCE", "NVIDIA", "RYZEN", "INTEL",
    "128GB", "256GB", "512GB", "1TB", "8GB", "12GB", "16GB", "24GB",
    "3050", "3050A", "4050", "4060", "5050", "144HZ", "165HZ", "140CM", "138CM"
}

def extract_model_code(title: str) -> Optional[str]:
    """Extracts true manufacturer model codes (must contain BOTH letters and digits, e.g. WGA244ZTIN, 15-FA2654TX, LS03H)."""
    tokens = re.findall(r"\b[A-Z0-9-]{5,18}\b", title.upper())
    for tok in tokens:
        if tok in STOP_WORDS:
            continue
        has_letter = bool(re.search(r"[A-Z]", tok))
        has_digit = bool(re.search(r"\d", tok))
        if has_letter and has_digit:
            return tok
    return None


def normalize_title(title: str) -> str:
    text = title.lower()
    # Normalize spaced units so "256 gb" matches "256gb" and "1.5 ton" matches "1.5ton"
    text = re.sub(r"\b(\d+(?:\.\d+)?)\s*(gb|tb|kg|ton|cm|inch|inches|star)\b", r"\1\2", text)
    noise = [
        "fully automatic", "front load", "front loading", "washing machine",
        "with", "and", "mobile phone", "5g", "smart", "led", "ultra hd",
        "ram", "rom", "ssd", "windows 11 home", "copper condenser"
    ]
    for word in noise:
        text = re.sub(rf"\b{re.escape(word)}\b", " ", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def slugify_sku(brand: str, title: str) -> str:
    clean = re.sub(r"[^A-Z0-9]+", "_", title.upper()).strip("_")
    prefix = brand.upper()[:4]
    return f"AUTO_{prefix}_{clean[:24]}"


def fetch_croma_candidates(query: str) -> List[Dict]:
    """Fetches product candidates from Croma's public search API."""
    url = f"https://api.croma.com/searchservices/v1/search?currentPage=0&query={requests.utils.quote(query)}:relevance&fields=FULL&channel=WEB&channelCode=400049"
    headers = {"Accept": "application/json", "Origin": "https://www.croma.com", "Referer": "https://www.croma.com/"}
    try:
        resp = requests.get(url, headers=headers, impersonate="chrome124", timeout=15)
        if resp.status_code != 200:
            print(f"[Croma Discovery] HTTP {resp.status_code} for '{query}'")
            return []
        products = resp.json().get("products", [])
        results = []
        for p in products[:12]:
            name = p.get("name", "").strip()
            p_url = p.get("url", "")
            if name and p_url:
                full_url = p_url if p_url.startswith("http") else f"https://www.croma.com{p_url}"
                results.append({
                    "title": name,
                    "norm_title": normalize_title(name),
                    "model_code": extract_model_code(name),
                    "url": full_url,
                })
        return results
    except Exception as exc:
        print(f"[Croma Discovery] Error for '{query}': {exc}")
        return []


def fetch_reliance_candidates(query: str) -> List[Dict]:
    """Fetches product candidates from Reliance Digital's public catalog search API."""
    url = f"https://www.reliancedigital.in/ext/raven-api/catalog/v1.0/products?q={requests.utils.quote(query)}&page_size=12"
    headers = {"Accept": "application/json", "Referer": "https://www.reliancedigital.in/"}
    try:
        resp = requests.get(url, headers=headers, impersonate="chrome124", timeout=15)
        if resp.status_code != 200:
            print(f"[Reliance Discovery] HTTP {resp.status_code} for '{query}'")
            return []
        items = resp.json().get("items", [])
        results = []
        for item in items[:12]:
            name = item.get("name", "").strip()
            slug = item.get("slug", "")
            if name and slug:
                full_url = f"https://www.reliancedigital.in/product/{slug}"
                results.append({
                    "title": name,
                    "norm_title": normalize_title(name),
                    "model_code": extract_model_code(name),
                    "url": full_url,
                })
        return results
    except Exception as exc:
        print(f"[Reliance Discovery] Error for '{query}': {exc}")
        return []


def pair_candidates(croma_list: List[Dict], reliance_list: List[Dict], category: str, brand: str) -> List[Dict]:
    """Matches identical products across retailers using exact model codes first, then fuzzy token similarity."""
    paired = []
    used_reliance = set()

    for c_item in croma_list:
        best_match: Optional[Tuple[int, Dict, str]] = None

        for idx, r_item in enumerate(reliance_list):
            if idx in used_reliance:
                continue

            # Tier 1: Exact manufacturer model code match
            if c_item["model_code"] and r_item["model_code"] and c_item["model_code"] == r_item["model_code"]:
                best_match = (idx, r_item, f"model_code:{c_item['model_code']}")
                break

            # Tier 2: High-confidence fuzzy token sort match
            score = fuzz.token_sort_ratio(c_item["norm_title"], r_item["norm_title"])
            if score >= 82:  # Threshold for considering a fuzzy match
                if best_match is None or score > float(best_match[2].split(":")[1]):
                    best_match = (idx, r_item, f"fuzzy:{score:.1f}")

        if best_match:
            r_idx, r_item, match_reason = best_match
            used_reliance.add(r_idx)
            paired.append({
                "sku_id": slugify_sku(brand, c_item["title"]),
                "category": category,
                "brand": brand,
                "product_name": c_item["title"],
                "match_method": match_reason,
                "urls": {
                    "Croma": c_item["url"],
                    "Reliance Digital": r_item["url"],
                },
            })

    return paired


def run_discovery(max_total_skus: int = 60) -> None:
    existing_catalog: List[Dict] = json.loads(CATALOG_PATH.read_text(encoding="utf-8")) if CATALOG_PATH.exists() else []
    known_urls = {
        url
        for entry in existing_catalog
        for url in entry.get("urls", {}).values()
    }
    known_ids = {entry["sku_id"] for entry in existing_catalog}

    newly_added = 0
    for seed in DISCOVERY_QUERIES:
        if len(existing_catalog) >= max_total_skus:
            break

        print(f"Discovering pairs for: {seed['query']}...")
        croma_hits = fetch_croma_candidates(seed["query"])
        time.sleep(random.uniform(1.5, 3.0))  # Polite jitter
        reliance_hits = fetch_reliance_candidates(seed["query"])
        time.sleep(random.uniform(1.5, 3.0))

        matches = pair_candidates(croma_hits, reliance_hits, seed["category"], seed["brand"])
        for match in matches:
            c_url = match["urls"]["Croma"]
            r_url = match["urls"]["Reliance Digital"]
            if c_url in known_urls or r_url in known_urls or match["sku_id"] in known_ids:
                continue

            existing_catalog.append(match)
            known_urls.update([c_url, r_url])
            known_ids.add(match["sku_id"])
            newly_added += 1
            print(f"  + Paired [{match['match_method']}]: {match['product_name']}")

            if len(existing_catalog) >= max_total_skus:
                break

    CATALOG_PATH.write_text(json.dumps(existing_catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDiscovery complete: added {newly_added} new SKU pairs. Total catalog size: {len(existing_catalog)} SKUs.")


if __name__ == "__main__":
    run_discovery(max_total_skus=60)
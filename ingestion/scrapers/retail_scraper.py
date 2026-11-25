import json
import re
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from curl_cffi import requests as cffi_requests
from ingestion.models import ProductSnapshot


def clean_price(price_str: str) -> float:
    """Extracts numeric float from strings like '139990.00' or '₹1,40,990.00'."""
    if not price_str:
        return 0.0
    cleaned = re.sub(r"[^\d.]", "", str(price_str))
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def extract_bank_discount(text: str) -> float:
    """Parses bank discount amounts like 'Instant Discount of Rs. 4000' -> 4000.0."""
    if not text:
        return 0.0
    matches = re.findall(
        r"(?:rs\.?|₹)\s*([\d,]+)\s*(?:instant\s*discount|cashback|off)",
        text,
        flags=re.IGNORECASE,
    )
    if not matches:
        matches = re.findall(
            r"(?:instant\s*discount|cashback)\s*(?:of)?\s*(?:rs\.?|₹)\s*([\d,]+)",
            text,
            flags=re.IGNORECASE,
        )
    amounts = [clean_price(m) for m in matches if 100 <= clean_price(m) <= 50000]
    return max(amounts) if amounts else 0.0


def parse_croma_redux_state(html: str) -> tuple[float, float, bool]:
    """Extracts exact sellingPrice, mrp, and stock from Croma's embedded pdpPriceReducer JSON."""
    mrp = 0.0
    selling_price = 0.0
    in_stock = True

    sp_match = re.search(
        r'"sellingPrice"\s*:\s*\{\s*"value"\s*:\s*"([\d.]+)"', html
    )
    mrp_match = re.search(
        r'"mrp"\s*:\s*\{\s*"value"\s*:\s*"([\d.]+)"', html
    )
    if sp_match:
        selling_price = clean_price(sp_match.group(1))
    if mrp_match:
        mrp = clean_price(mrp_match.group(1))

    if re.search(r'"stockLevelStatus"\s*:\s*"outOfStock"', html, re.IGNORECASE):
        in_stock = False

    return mrp, selling_price, in_stock


def parse_json_ld(soup: BeautifulSoup) -> dict:
    """Extracts structured Product price & availability from Schema.org JSON-LD (Reliance Digital)."""
    data = {"selling_price": 0.0, "in_stock": True}
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            payload = json.loads(script.string or "{}")
            items = payload if isinstance(payload, list) else [payload]
            for item in items:
                if item.get("@type") == "Product":
                    offers = item.get("offers", {})
                    if isinstance(offers, list):
                        offers = offers[0] if offers else {}
                    price = offers.get("price") or offers.get("lowPrice")
                    if price:
                        data["selling_price"] = clean_price(price)
                    avail = str(offers.get("availability", ""))
                    if "OutOfStock" in avail:
                        data["in_stock"] = False
        except Exception:
            continue
    return data


def scrape_product(sku_meta: dict, retailer: str, url: str) -> ProductSnapshot | None:
    """Fetches product page via curl_cffi TLS impersonation and validates via Pydantic."""
    print(f"🔍 Scraping [{retailer}] -> {sku_meta['product_name']}...")

    headers = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-IN,en;q=0.9",
    }

    try:
        resp = cffi_requests.get(url, impersonate="chrome", headers=headers, timeout=25)
        resp.raise_for_status()
        html = resp.text
    except Exception as e:
        print(f"❌ HTTP fetch failed for {url}: {e}")
        return None

    soup = BeautifulSoup(html, "html.parser")
    full_text = soup.get_text(" ", strip=True)

    mrp = 0.0
    selling_price = 0.0
    in_stock = True

    # 1. Retailer-specific structured state extraction
    if "croma.com" in url.lower():
        mrp, selling_price, in_stock = parse_croma_redux_state(html)
    else:
        ld_data = parse_json_ld(soup)
        selling_price = ld_data["selling_price"]
        in_stock = ld_data["in_stock"]

    # 2. Fallback regex if structured extraction missed anything
    if selling_price == 0.0:
        price_matches = re.findall(r"₹\s*([\d,]+(?:\.\d{2})?)", full_text)
        valid_prices = [clean_price(p) for p in price_matches if clean_price(p) >= 1000]
        if valid_prices:
            selling_price = valid_prices[0]

    if mrp == 0.0:
        mrp_match = re.search(r"MRP[:\s]*₹\s*([\d,]+(?:\.\d{2})?)", full_text, re.IGNORECASE)
        if mrp_match:
            mrp = clean_price(mrp_match.group(1))
    if mrp < selling_price:
        mrp = selling_price

    if re.search(r"\b(out of stock|sold out|currently unavailable)\b", full_text, re.IGNORECASE):
        in_stock = False

    # 3. Extract Bank Offer snippet & discount value
    bank_snippet_match = re.search(
        r"((?:Instant Discount|Cashback)[^.]{0,100}(?:Bank|Card|EMI)[^.]{0,60})",
        full_text,
        re.IGNORECASE,
    )
    bank_offer_text = bank_snippet_match.group(1).strip() if bank_snippet_match else None
    bank_discount = extract_bank_discount(bank_offer_text or html)
    effective_price = max(selling_price - bank_discount, 0.0)

    # 4. Validate with Pydantic
    try:
        snapshot = ProductSnapshot(
            scraped_at=datetime.now(timezone.utc),
            retailer=retailer,
            sku_id=sku_meta["sku_id"],
            category=sku_meta["category"],
            brand=sku_meta["brand"],
            product_name=sku_meta["product_name"],
            mrp=mrp,
            selling_price=selling_price,
            bank_offer_text=bank_offer_text,
            bank_discount_amount=bank_discount,
            effective_price=effective_price,
            in_stock=in_stock,
        )
        print(
            f"   ✅ {retailer} | MRP: ₹{mrp:,.0f} | Price: ₹{selling_price:,.0f} "
            f"| Bank Off: ₹{bank_discount:,.0f} | Effective: ₹{effective_price:,.0f}"
        )
        return snapshot
    except Exception as e:
        print(f"   ⚠️ Validation failed for {sku_meta['sku_id']} ({retailer}): {e}")
        return None
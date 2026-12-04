import json
import random
import time
from pathlib import Path
from ingestion.db import init_raw_table, insert_snapshots
from ingestion.scrapers.retail_scraper import scrape_product


def run_pipeline():
    catalog_path = Path(__file__).parent / "config" / "sku_catalog.json"
    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    init_raw_table()
    valid_snapshots = []

    for sku in catalog:
        for retailer, url in sku["urls"].items():
            snapshot = scrape_product(sku, retailer, url)
            if snapshot:
                valid_snapshots.append(snapshot)
            # Polite random delay between requests (2 to 5 seconds)
            time.sleep(random.uniform(1.2, 2.8))

    insert_snapshots(valid_snapshots)
    print(f"\n🎉 Pipeline finished! Successfully stored {len(valid_snapshots)} snapshots.")


if __name__ == "__main__":
    run_pipeline()
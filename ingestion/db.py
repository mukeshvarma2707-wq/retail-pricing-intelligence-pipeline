import os
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv
from ingestion.models import ProductSnapshot

load_dotenv()


def get_connection():
    return psycopg2.connect(os.getenv("DATABASE_URL"))


def init_raw_table():
    create_sql = """
    CREATE SCHEMA IF NOT EXISTS raw;

    CREATE TABLE IF NOT EXISTS raw.daily_price_snapshots (
        id SERIAL PRIMARY KEY,
        scraped_at TIMESTAMPTZ NOT NULL,
        retailer VARCHAR(50) NOT NULL,
        sku_id VARCHAR(50) NOT NULL,
        category VARCHAR(50) NOT NULL,
        brand VARCHAR(50) NOT NULL,
        product_name VARCHAR(255) NOT NULL,
        mrp NUMERIC(10, 2) NOT NULL,
        selling_price NUMERIC(10, 2) NOT NULL,
        bank_offer_text TEXT,
        bank_discount_amount NUMERIC(10, 2) DEFAULT 0,
        effective_price NUMERIC(10, 2) NOT NULL,
        in_stock BOOLEAN NOT NULL
    );
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(create_sql)
        conn.commit()
    print("✅ Verified raw.daily_price_snapshots table in Neon Postgres.")


def insert_snapshots(snapshots: list[ProductSnapshot]):
    if not snapshots:
        print("⚠️ No valid snapshots to insert.")
        return

    insert_sql = """
    INSERT INTO raw.daily_price_snapshots (
        scraped_at, retailer, sku_id, category, brand, product_name,
        mrp, selling_price, bank_offer_text, bank_discount_amount,
        effective_price, in_stock
    ) VALUES %s
    """
    values = [
        (
            s.scraped_at,
            s.retailer,
            s.sku_id,
            s.category,
            s.brand,
            s.product_name,
            s.mrp,
            s.selling_price,
            s.bank_offer_text,
            s.bank_discount_amount,
            s.effective_price,
            s.in_stock,
        )
        for s in snapshots
    ]

    with get_connection() as conn:
        with conn.cursor() as cur:
            execute_values(cur, insert_sql, values)
        conn.commit()
    print(f"✅ Inserted {len(snapshots)} rows into Neon Postgres.")
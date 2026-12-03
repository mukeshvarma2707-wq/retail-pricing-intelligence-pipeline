# Retail Pricing Intelligence & Competitor Parity Pipeline

An end-to-end, automated data engineering and business intelligence pipeline that tracks daily product pricing, MRP anchoring discrepancies, instant bank card offers, and stock availability across **Croma** and **Reliance Digital**.

---

## Architecture

```text
┌─────────────────────────────┐      ┌──────────────────────────┐
│  Retailer Product Pages     │      │  GitHub Actions (CRON)   │
│  (Croma & Reliance Digital) │─────▶│  Twice-Daily Execution   │
└─────────────────────────────┘      └────────────┬─────────────┘
                                                  │
                                                  ▼
┌─────────────────────────────┐      ┌──────────────────────────┐
│  Neon PostgreSQL (Cloud)    │◀─────│  Python Ingestion Layer  │
│  raw.daily_price_snapshots  │      │  curl_cffi + Pydantic v2 │
└──────────────┬──────────────┘      └──────────────────────────┘
               │
               ▼
┌─────────────────────────────┐      ┌──────────────────────────┐
│  dbt Core Warehouse         │─────▶│  Power BI Desktop        │
│  • stg_price_snapshots      │      │  • Market Parity         │
│  • int_price_scd2 (SCD-2)   │      │  • Bank & MRP Analysis   │
│  • fct_competitor_parity    │      │  • Trends & Stockouts    │
└─────────────────────────────┘      └──────────────────────────┘
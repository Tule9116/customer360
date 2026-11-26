"""
Load CSV outputs → Supabase (PostgreSQL)
=========================================
Chạy sau khi các ETL đã xong và có đủ file CSV trong OUTPUT_PATH.
Dùng psycopg2 để upsert vào Supabase.

Cài thêm: pip install psycopg2-binary python-dotenv
"""

import logging
import os

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

# ─── Config – đặt trong file .env ─────────────────────────────────────────────
# DATABASE_URL=postgresql://postgres.xxx:[PASSWORD]@aws-1-ap-south-1.pooler.supabase.com:6543/postgres?pgbouncer=true
OUTPUT_PATH = os.getenv("OUTPUT_PATH", "/Users/TuLe/Data_Engineer/customer360/data")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


def get_conn():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL chưa được set trong file .env")
    # psycopg2 không hỗ trợ ?pgbouncer=true, strip ra trước khi connect
    url = url.split("?")[0]
    return psycopg2.connect(url, sslmode="require")


def upsert_dim_customer(conn, df: pd.DataFrame):
    sql = """
        INSERT INTO dim_customer (user_id, contract_id, full_name, age, gender, city, package, joined_date, is_active)
        VALUES %s
        ON CONFLICT (user_id) DO UPDATE SET
            contract_id  = EXCLUDED.contract_id,
            full_name    = EXCLUDED.full_name,
            package      = EXCLUDED.package,
            is_active    = EXCLUDED.is_active
    """
    rows = [tuple(r) for r in df[["user_id","contract_id","full_name","age","gender","city","package","joined_date","is_active"]].values]
    with conn.cursor() as cur:
        execute_values(cur, sql, rows)
    conn.commit()
    log.info(f"Upserted {len(rows)} customers")


def upsert_keyword_category(conn, df: pd.DataFrame):
    sql = """
        INSERT INTO dim_keyword_category (keyword, category, source)
        VALUES %s
        ON CONFLICT (keyword) DO UPDATE SET
            category = EXCLUDED.category,
            source   = EXCLUDED.source
    """
    rows = [tuple(r) for r in df[["keyword","category","source"]].values]
    with conn.cursor() as cur:
        execute_values(cur, sql, rows)
    conn.commit()
    log.info(f"Upserted {len(rows)} keyword mappings")


def insert_search_behavior(conn, df: pd.DataFrame):
    sql = """
        INSERT INTO fact_search_behavior (user_id, most_search_t6, category_t6, most_search_t7, category_t7, type, "group")
        VALUES %s
        ON CONFLICT DO NOTHING
    """
    rows = [tuple(r) for r in df[["user_id","most_search_t6","category_t6","most_search_t7","category_t7","type","group"]].values]
    with conn.cursor() as cur:
        execute_values(cur, sql, rows)
    conn.commit()
    log.info(f"Inserted {len(rows)} search behavior records")


def insert_content_behavior(conn, df: pd.DataFrame):
    cols = ["Contract","Total_Truyen_Hinh","Total_Phim_Truyen","Total_The_Thao",
            "Total_Thieu_Nhi","Total_Giai_Tri","MostWatch","Taste","Active","period_start","period_end"]
    existing_cols = [c for c in cols if c in df.columns]

    sql = """
        INSERT INTO fact_content_behavior
            (contract_id, total_truyen_hinh, total_phim_truyen, total_the_thao,
             total_thieu_nhi, total_giai_tri, most_watch, taste, active, period_start, period_end)
        VALUES %s
        ON CONFLICT DO NOTHING
    """
    # float('nan') không insert được vào bigint → đổi thành None (NULL)
    def clean(v):
        if isinstance(v, float) and (v != v):  # nan check
            return None
        return v

    rows = [tuple(clean(v) for v in r) for r in df[existing_cols].itertuples(index=False, name=None)]
    with conn.cursor() as cur:
        execute_values(cur, sql, rows)
    conn.commit()
    log.info(f"Inserted {len(rows)} content behavior records")


def run():
    log.info("=== Load to Supabase START ===")
    conn = get_conn()

    # 1. Customers
    cust_path = os.path.join(OUTPUT_PATH, "..", "data", "fake_customers.csv")
    cust_df = pd.read_csv(cust_path)
    upsert_dim_customer(conn, cust_df)

    # 2. Keyword mapping
    kw_path = os.path.join(OUTPUT_PATH, "dim_keyword_category.csv")
    if os.path.exists(kw_path):
        upsert_keyword_category(conn, pd.read_csv(kw_path))

    # 3. Search behavior – load toàn bộ, không filter theo dim_customer
    sb_path = os.path.join(OUTPUT_PATH, "fact_search_behavior.csv")
    if os.path.exists(sb_path):
        sb_df = pd.read_csv(sb_path)
        sb_df["user_id"] = sb_df["user_id"].astype(str)
        log.info(f"Search behavior: {len(sb_df):,} rows")
        insert_search_behavior(conn, sb_df)

    # 4. Content behavior – sample 10% để giảm tải
    cb_path = os.path.join(OUTPUT_PATH, "fact_content_behavior.csv")
    if os.path.exists(cb_path):
        cb_df = pd.read_csv(cb_path)
        cb_df["Contract"] = cb_df["Contract"].astype(str)
        cb_df = cb_df.sample(frac=0.1, random_state=42)
        log.info(f"Content behavior: sampled {len(cb_df):,} rows")
        insert_content_behavior(conn, cb_df)

    conn.close()
    log.info("=== Load to Supabase DONE ===")


if __name__ == "__main__":
    run()

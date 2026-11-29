"""
Load CSV outputs → Supabase (PostgreSQL)
=========================================
Full refresh: TRUNCATE mọi bảng → nạp lại toàn bộ → commit 1 lần (lỗi ở đâu cũng rollback hết).
Chạy sau khi đã có đủ CSV trong OUTPUT_PATH (ETL + etl/build_marts.py).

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

TABLES = ["dim_user", "dim_customer", "dim_keyword_category",
          "fact_search_behavior", "fact_content_behavior", "mart_content_category"]

# Tên cột CSV (Spark ghi ra) → tên cột Supabase (schema.sql)
CONTENT_RENAME = {
    "Contract": "contract_id",
    "Total_Truyen_Hinh": "total_truyen_hinh",
    "Total_Phim_Truyen": "total_phim_truyen",
    "Total_The_Thao": "total_the_thao",
    "Total_Thieu_Nhi": "total_thieu_nhi",
    "Total_Giai_Tri": "total_giai_tri",
    "MostWatch": "most_watch",
    "Taste": "taste",
    "Active": "active",
}


def get_conn():
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL chưa được set trong file .env")
    # psycopg2 không hỗ trợ ?pgbouncer=true, strip ra trước khi connect
    url = url.split("?")[0]
    return psycopg2.connect(url, sslmode="require")


def read(name: str, ids: list[str]) -> pd.DataFrame:
    """Đọc CSV: cột ID giữ dạng chữ (không mất số 0); chữ "NA"/"null" giữ nguyên, chỉ ô rỗng mới là NULL."""
    return pd.read_csv(os.path.join(OUTPUT_PATH, name),
                       dtype={c: str for c in ids},
                       keep_default_na=False, na_values=[""])


def to_py(v):
    """NaN → None (NULL); numpy int/float → int/float của Python (psycopg2 không nhận kiểu numpy)."""
    if pd.isna(v):
        return None
    return v.item() if hasattr(v, "item") else v


def insert_df(conn, table: str, df: pd.DataFrame, cols: list[str]):
    """INSERT df[cols] vào table. KHÔNG commit ở đây — commit 1 lần ở cuối run()."""
    rows = [tuple(to_py(v) for v in r) for r in df[cols].itertuples(index=False, name=None)]
    cols_sql = ", ".join(f'"{c}"' for c in cols)      # ngoặc kép vì có cột tên "group" (từ khoá SQL)
    with conn.cursor() as cur:
        execute_values(cur, f"INSERT INTO {table} ({cols_sql}) VALUES %s", rows, page_size=1000)
    log.info(f"{table}: {len(rows):,} rows")


def run():
    log.info("=== Load to Supabase START ===")

    # ─── 1. Đọc + chuẩn bị (chưa đụng tới database) ─────────────────────────
    cust = read("fake_customers.csv", ids=["user_id", "contract_id"])
    kw = read("dim_keyword_category.csv", ids=["keyword"]).drop_duplicates(subset=["keyword"])
    search = read("fact_search_behavior.csv", ids=["user_id"])
    users = pd.DataFrame({"user_id": search["user_id"].unique()})

    content = read("fact_content_behavior.csv", ids=["Contract"])
    content = content[content["Contract"].isin(cust["contract_id"])]           # chỉ hợp đồng của 1000 khách
    content = content.rename(columns=CONTENT_RENAME)

    mart = read("mart_content_category.csv", ids=[])

    # ─── 2. Nạp: 1 transaction, bảng cha trước bảng con (theo FK) ──────────
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(f"TRUNCATE {', '.join(TABLES)}")

        insert_df(conn, "dim_user", users, ["user_id"])
        insert_df(conn, "dim_customer", cust, ["user_id", "contract_id", "full_name", "age", "gender",
                                    "city", "package", "joined_date", "is_active"])
        insert_df(conn, "dim_keyword_category", kw, ["keyword", "category", "source"])
        insert_df(conn, "fact_search_behavior", search, ["user_id", "most_search_t6", "category_t6",
                                                         "most_search_t7", "category_t7", "type", "group"])
        insert_df(conn, "fact_content_behavior", content, list(CONTENT_RENAME.values()) + ["period_start", "period_end"])
        insert_df(conn, "mart_content_category", mart, list(mart.columns))

        conn.commit()
        log.info("Committed")
    except Exception:
        conn.rollback()
        log.error("Lỗi → rollback, database giữ nguyên như trước khi chạy")
        raise

    # ─── 3. Kiểm tra: đếm lại trên database, so với số dòng đã chuẩn bị ─────
    expected = {"dim_user": len(users), "dim_customer": len(cust), "dim_keyword_category": len(kw),
                "fact_search_behavior": len(search), "fact_content_behavior": len(content),
                "mart_content_category": len(mart)}
    with conn.cursor() as cur:
        for table, n in expected.items():
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            got = cur.fetchone()[0]
            status = "OK" if got == n else "MISMATCH"
            log.info(f"  {status:8} {table:24} db={got:>8,}  csv={n:>8,}")
    conn.close()
    log.info("=== Load to Supabase DONE ===")


if __name__ == "__main__":
    run()

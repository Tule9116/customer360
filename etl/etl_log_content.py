"""
ETL: Log Content → fact_content_behavior
==========================================
Đọc JSON log_content theo date range
→ category AppName → pivot → most_watch + taste + active
→ lưu CSV + Supabase
"""

import logging
import os
from datetime import datetime, timedelta

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

# ─── Config ───────────────────────────────────────────────────────────────────
BASE_PATH   = os.getenv("LOG_CONTENT_PATH", "/Users/TuLe/Data_Engineer/DE/dataset/extracted_data/Dataset/log_content")
OUTPUT_PATH = os.getenv("OUTPUT_PATH", "/Users/TuLe/Data_Engineer/customer360/data")
START_DATE  = os.getenv("CONTENT_START", "20220401")
END_DATE    = os.getenv("CONTENT_END",   "20220407")

os.makedirs(OUTPUT_PATH, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(os.path.join(OUTPUT_PATH, "etl_log_content.log"), encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

APPNAME_MAP = {
    "CHANNEL": "Truyen_Hinh",
    "RELAX":   "Giai_Tri",
    "CHILD":   "Thieu_Nhi",
    "FIMS":    "Phim_Truyen",
    "VOD":     "Phim_Truyen",
    "KPLUS":   "The_Thao",
    "SPORT":   "The_Thao",
}


# ─── Helpers ─────────────────────────────────────────────────────────────────
def date_range(start: str, end: str) -> list[str]:
    s = datetime.strptime(start, "%Y%m%d")
    e = datetime.strptime(end, "%Y%m%d")
    return [(s + timedelta(days=i)).strftime("%Y%m%d") for i in range((e - s).days + 1)]


def get_spark() -> SparkSession:
    return (
        SparkSession.builder
        .appName("C360_LogContent")
        .config("spark.driver.memory", "8g")
        .config("spark.sql.shuffle.partitions", "20")
        .getOrCreate()
    )


# ─── Transform functions ──────────────────────────────────────────────────────
def category_appname(df: DataFrame) -> DataFrame:
    """Map AppName → Type category."""
    expr = F.col("AppName")
    mapped = (
        F.when(expr == "CHANNEL", "Truyen_Hinh")
         .when(expr == "RELAX",   "Giai_Tri")
         .when(expr == "CHILD",   "Thieu_Nhi")
         .when(expr.isin("FIMS", "VOD"), "Phim_Truyen")
         .when(expr.isin("KPLUS", "SPORT"), "The_Thao")
    )
    return (
        df.select("_source.*")
        .withColumn("Type", mapped)
        .select("Contract", "Type", "TotalDuration")
        .filter(F.col("Contract") != "0")
        .filter(F.col("Type").isNotNull())
    )


def pivot_by_type(df: DataFrame) -> DataFrame:
    return df.groupBy("Contract").pivot("Type").sum("TotalDuration")


def add_most_watch(df: DataFrame) -> DataFrame:
    cols = ["Truyen_Hinh", "Phim_Truyen", "The_Thao", "Thieu_Nhi", "Giai_Tri"]
    existing = [c for c in cols if c in df.columns]
    greatest_expr = F.greatest(*[F.coalesce(F.col(c), F.lit(0)) for c in existing])
    df = df.withColumn("_max", greatest_expr)
    expr = F.lit(None).cast("string")
    for c in existing:
        expr = F.when(F.col("_max") == F.col(c), F.lit(c)).otherwise(expr)
    return df.withColumn("MostWatch", expr).drop("_max")


def add_taste(df: DataFrame) -> DataFrame:
    cols = ["Truyen_Hinh", "Phim_Truyen", "The_Thao", "Thieu_Nhi", "Giai_Tri"]
    existing = [c for c in cols if c in df.columns]
    taste_parts = [F.when(F.col(c).isNotNull(), F.lit(c)) for c in existing]
    return df.withColumn("Taste", F.concat_ws("-", *taste_parts))


def add_active(df: DataFrame) -> DataFrame:
    """Active = High nếu xem > 4 ngày trong kỳ."""
    window = Window.partitionBy("Contract")
    return (
        df.withColumn("Active", F.when(F.count("Date").over(window) > 4, "High").otherwise("Low"))
        .drop("Date")
    )


def aggregate_period(df: DataFrame) -> DataFrame:
    cols = ["Truyen_Hinh", "Phim_Truyen", "The_Thao", "Thieu_Nhi", "Giai_Tri"]
    existing = [c for c in cols if c in df.columns]
    agg_exprs = [F.sum(c).alias(f"Total_{c}") for c in existing]
    return df.groupBy("Contract").agg(
        *agg_exprs,
        F.first("MostWatch").alias("MostWatch"),
        F.first("Taste").alias("Taste"),
        F.first("Active").alias("Active"),
    )


# ─── Per-day ETL ─────────────────────────────────────────────────────────────
def etl_one_day(spark: SparkSession, date_str: str) -> DataFrame:
    path = os.path.join(BASE_PATH, f"{date_str}.json")
    if not os.path.exists(path):
        log.warning(f"File not found: {path}, skipping")
        return None
    df = spark.read.json(path)
    df = category_appname(df)
    df = pivot_by_type(df)
    df = add_most_watch(df)
    df = add_taste(df)
    df = df.withColumn("Date", F.to_date(F.lit(date_str), "yyyyMMdd"))
    df = add_active(df)
    return df


# ─── Main ─────────────────────────────────────────────────────────────────────
def run_pipeline():
    spark = get_spark()
    log.info(f"=== ETL Log Content START | {START_DATE} → {END_DATE} ===")

    dates = date_range(START_DATE, END_DATE)
    log.info(f"Processing {len(dates)} days: {dates}")

    result = None
    for d in dates:
        day_df = etl_one_day(spark, d)
        if day_df is None:
            continue
        result = day_df if result is None else result.union(day_df)

    if result is None:
        log.error("No data found for the given date range")
        spark.stop()
        return

    final = aggregate_period(result)
    final = final.withColumn("period_start", F.to_date(F.lit(START_DATE), "yyyyMMdd")) \
                 .withColumn("period_end",   F.to_date(F.lit(END_DATE),   "yyyyMMdd"))

    final.show(10, truncate=False)

    out = os.path.join(OUTPUT_PATH, "fact_content_behavior.csv")
    final.toPandas().to_csv(out, index=False)
    log.info(f"Saved: {out}")

    log.info("=== ETL Log Content DONE ===")
    spark.stop()


if __name__ == "__main__":
    run_pipeline()

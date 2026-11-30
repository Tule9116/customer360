"""
ETL: Log Search → fact_search_behavior
=======================================
Đọc parquet log_search → tìm most_search per user per kỳ (t6 = 1–2/6/2022, t7 = 1–2/7/2022)
→ gọi etl_keyword_category để map category
→ so sánh t6 vs t7 → lưu CSV + Supabase
"""

import logging
import os
import sys

import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

sys.path.append(os.path.dirname(__file__))
from etl_keyword_category import run as build_keyword_mapping

# ─── Config ───────────────────────────────────────────────────────────────────
BASE_PATH   = os.getenv("LOG_SEARCH_PATH", "/Users/TuLe/Data_Engineer/DE/dataset/extracted_data/Dataset/log_search")
OUTPUT_PATH = os.getenv("OUTPUT_PATH", "/Users/TuLe/Data_Engineer/customer360/data")
MAPPING_CACHE = os.getenv("KEYWORD_MAPPING_CACHE")

# Mỗi kỳ chỉ lấy 2 ngày, KHÔNG phải cả tháng: mapping từ khoá mới phủ 4 ngày này.
# Chạy thử 7 ngày/kỳ: 58,260 từ khoá chưa có mapping, nhóm Other tăng từ ~15% lên ~30% → chưa dùng.
MONTH_DATE_CONFIG: dict[str, list[str]] = {
    "t6": ["20220601", "20220602"],
    "t7": ["20220701", "20220702"],
}

os.makedirs(OUTPUT_PATH, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(os.path.join(OUTPUT_PATH, "etl_log_search.log"), encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


def get_spark() -> SparkSession:
    return (
        SparkSession.builder
        .appName("C360_LogSearch")
        .config("spark.driver.memory", "8g")
        .config("spark.sql.shuffle.partitions", "20")
        .getOrCreate()
    )


def read_monthly_data(spark: SparkSession, dates: list[str]) -> DataFrame:
    paths = [os.path.join(BASE_PATH, d) for d in dates]
    log.info(f"Reading {dates}")
    df = spark.read.parquet(*paths)
    log.info(f"  → {df.count():,} records")
    return df


def compute_most_search(df: DataFrame) -> DataFrame:
    cleaned = df.select("user_id", "keyword").filter(
        F.col("user_id").isNotNull() & F.col("keyword").isNotNull()
    )
    agg = cleaned.groupBy("user_id", "keyword").agg(F.count("*").alias("total"))
    window = Window.partitionBy("user_id").orderBy(F.col("total").desc(), F.col("keyword").asc())
    return (
        agg.withColumn("rank", F.row_number().over(window))
        .filter(F.col("rank") == 1)
        .select("user_id", F.col("keyword").alias("most_search"))
    )


def get_distinct_keywords(*dfs: DataFrame) -> list[str]:
    combined = dfs[0].select("most_search")
    for df in dfs[1:]:
        combined = combined.union(df.select("most_search"))
    rows = combined.distinct().filter(F.col("most_search").isNotNull()).collect()
    keywords = [r[0] for r in rows]
    log.info(f"Distinct keywords: {len(keywords):,}")
    return keywords


def apply_category(spark: SparkSession, most_search_df: DataFrame, mapping_pdf: pd.DataFrame) -> DataFrame:
    cat_sdf = spark.createDataFrame(mapping_pdf[["keyword", "category"]])
    return (
        most_search_df
        .join(cat_sdf, most_search_df["most_search"] == cat_sdf["keyword"], how="left")
        .select("user_id", "most_search", F.coalesce(F.col("category"), F.lit("Other")).alias("category"))
    )


def compare_months(cat_t6: DataFrame, cat_t7: DataFrame) -> DataFrame:
    t6 = cat_t6.select("user_id",
                        F.col("most_search").alias("most_search_t6"),
                        F.col("category").alias("category_t6"))
    t7 = cat_t7.select("user_id",
                        F.col("most_search").alias("most_search_t7"),
                        F.col("category").alias("category_t7"))
    t6_null = F.col("category_t6").isNull()
    t7_null = F.col("category_t7").isNull()
    return (
        t6.join(t7, on="user_id", how="outer")
        .withColumn("type",
            F.when(t7_null, "Only_T6")
             .when(t6_null, "Only_T7")
             .when(F.col("category_t6") == F.col("category_t7"), "Same")
             .otherwise("Changed"))
        .withColumn("group",
            F.when(F.col("category_t6") == F.col("category_t7"), F.col("category_t6"))
             .otherwise(F.concat_ws(" | ", F.col("category_t6"), F.col("category_t7"))))
    )


def run_pipeline():
    spark = get_spark()
    log.info("=== ETL Log Search START ===")

    raw_t6 = read_monthly_data(spark, MONTH_DATE_CONFIG["t6"])
    raw_t7 = read_monthly_data(spark, MONTH_DATE_CONFIG["t7"])

    most_t6 = compute_most_search(raw_t6)
    most_t7 = compute_most_search(raw_t7)

    # Gọi module mapping riêng biệt
    keywords = get_distinct_keywords(most_t6, most_t7)
    if MAPPING_CACHE:
        mapping_pdf = pd.read_csv(MAPPING_CACHE, dtype=str, keep_default_na=False)
        missing = set(keywords) - set(mapping_pdf["keyword"])
        log.info(f"Reuse mapping {MAPPING_CACHE}: {len(missing):,} keywords chưa có -> Other")
    else:
        mapping_pdf = build_keyword_mapping(keywords)
    mapping_pdf = mapping_pdf.drop_duplicates(subset="keyword")
                 
    cat_t6 = apply_category(spark, most_t6, mapping_pdf)
    cat_t7 = apply_category(spark, most_t7, mapping_pdf)

    final = compare_months(cat_t6, cat_t7)
    dup = final.groupBy("user_id").count().filter(F.col("count") >= 2).count()
    if dup > 0:
        raise ValueError(f"{dup:,} user_id bị trùng sau compare_months")
    final.show(10, truncate=False)

    out = os.path.join(OUTPUT_PATH, "fact_search_behavior.csv")
    final.toPandas().to_csv(out, index=False)
    log.info(f"Saved: {out}")

    log.info("=== ETL Log Search DONE ===")
    spark.stop()


if __name__ == "__main__":
    run_pipeline()

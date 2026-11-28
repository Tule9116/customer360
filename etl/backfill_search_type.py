"""Backfill: tính toán lại type/group cho fact_search_behavior.csv bằng compare_months() từ ETL Log Search
Không đọc lại log, Không call Ollama."""
import os
from pyspark.sql import functions as F
from etl_log_search import get_spark, compare_months, OUTPUT_PATH

src = os.path.join(OUTPUT_PATH, "fact_search_behavior.csv")
spark = get_spark()
old = spark.read.csv(src, header=True, multiLine=True, escape='"')

cat_t6 = (old.select("user_id",
                    F.col("most_search_t6").alias("most_search"),
                    F.col("category_t6").alias("category")
                    ).filter(F.col("most_search").isNotNull())
                )
cat_t7 = (old.select("user_id",
                    F.col("most_search_t7").alias("most_search"),
                    F.col("category_t7").alias("category")
                    ).filter(F.col("most_search").isNotNull())
                )

new = compare_months(cat_t6,cat_t7)
print(new.count())
new.groupBy("type").count().show()
new.toPandas().to_csv("/tmp/c360_test/fact_search_behavior.csv", index=False)
spark.stop()
            
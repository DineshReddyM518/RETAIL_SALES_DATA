# Databricks notebook source
# MAGIC %md
# MAGIC # Step 2: Load Bronze tables (Auto Loader, new files only)

# COMMAND ----------

import re
from pyspark.sql import functions as F

CATALOG = "workspace"
BASE = f"/Volumes/{CATALOG}/lf_landing/files"
STATE = f"/Volumes/{CATALOG}/lf_landing/state"   # remembers which files are loaded

spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.lf_landing.state")

def clean(name):
    # "Ship (P/U) Date" -> "ship_p_u_date"
    return re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_").lower()

def load_bronze(source):
    df = (spark.readStream.format("cloudFiles")
          .option("cloudFiles.format", "csv")
          .option("cloudFiles.schemaLocation", f"{STATE}/{source}/schema")
          .option("header", True)
          .option("multiLine", True)
          .option("escape", '"')
          .load(f"{BASE}/{source}/"))

    cols = [F.col(f"`{c}`").alias(c if c == "_rescued_data" else clean(c)) for c in df.columns]

    out = df.select(
        *cols,
        F.col("_metadata.file_name").alias("_source_file"),
        F.to_date(F.regexp_extract("_metadata.file_name", r"(\d{4}-\d{2}-\d{2})", 1)).alias("_file_date"),
        F.current_timestamp().alias("_loaded_at"),
    )

    (out.writeStream
        .option("checkpointLocation", f"{STATE}/{source}/checkpoint")
        .trigger(availableNow=True)
        .toTable(f"{CATALOG}.lf_bronze.{source}")
        .awaitTermination())

# COMMAND ----------

# Every file name must contain a date, e.g. sale_2026-12-22.csv
bad = [f.path for s in ["sale", "soh", "dispatch"]
       for f in dbutils.fs.ls(f"{BASE}/{s}/")
       if not re.search(r"\d{4}-\d{2}-\d{2}", f.name)]
if bad:
    raise ValueError(f"Rename or remove these files (no date in name): {bad}")

for source in ["sale", "soh", "dispatch"]:
    load_bronze(source)

# COMMAND ----------

# Check: rows per file
for source in ["sale", "soh", "dispatch"]:
    print(source)
    display(spark.table(f"{CATALOG}.lf_bronze.{source}")
            .groupBy("_source_file", "_file_date").count())

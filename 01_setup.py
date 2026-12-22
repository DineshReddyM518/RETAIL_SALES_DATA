# Databricks notebook source
# MAGIC %md
# MAGIC # Step 1: Setup (schemas, landing Volume, folders)

# COMMAND ----------

CATALOG = "workspace"  # default catalog in Free Edition

for schema in ["lf_landing", "lf_bronze", "lf_silver", "lf_gold"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{schema}")

spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.lf_landing.files")

# COMMAND ----------

BASE = f"/Volumes/{CATALOG}/lf_landing/files"
for folder in ["sale", "soh", "dispatch"]:
    dbutils.fs.mkdirs(f"{BASE}/{folder}")
display(dbutils.fs.ls(BASE))

# COMMAND ----------

# MAGIC %md
# MAGIC Upload each CSV to its folder, then run the cell below.

# COMMAND ----------

for folder in ["sale", "soh", "dispatch"]:
    df = spark.read.option("header", True).option("multiLine", True).option("escape", '"').csv(f"{BASE}/{folder}/")
    print(folder, df.count(), "rows,", len(df.columns), "columns")

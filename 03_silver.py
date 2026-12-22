# Databricks notebook source
# MAGIC %md
# MAGIC # Step 3: Clean Bronze into Silver

# COMMAND ----------

from pyspark.sql import functions as F, Window

CATALOG = "workspace"

def read_bronze(name):
    df = spark.table(f"{CATALOG}.lf_bronze.{name}").drop("_rescued_data")
    # trim spaces; blank text becomes NULL
    return df.select(*[
        F.when(F.trim(F.col(c)) == "", None).otherwise(F.trim(F.col(c))).alias(c) if t == "string" else F.col(c)
        for c, t in df.dtypes])

def to_number(df, cols, dtype="decimal(18,2)"):
    # removes commas; bad values such as #DIV/0! become NULL
    for c in cols:
        df = df.withColumn(c, F.expr(f"try_cast(replace(`{c}`, ',', '') AS {dtype})"))
    return df

def to_day(df, col, fmt):
    return df.withColumn(col, F.expr(f"cast(try_to_timestamp(`{col}`, '{fmt}') AS date)"))

def latest_file(df, key):
    # if the same date arrives in several files, keep only the newest file's rows
    w = Window.partitionBy(key).orderBy(F.col("_file_date").desc(), F.col("_loaded_at").desc(), F.col("_source_file").desc())
    return df.withColumn("_rank", F.dense_rank().over(w)).filter("_rank = 1").drop("_rank")

def save(df, name):
    (df.write.mode("overwrite").option("overwriteSchema", True)
       .saveAsTable(f"{CATALOG}.lf_silver.{name}"))

# COMMAND ----------

# SALE
sale = read_bronze("sale")

# move the shifted sub class back from lead_name2
shifted = F.col("sub_class_description").isNull() & ~F.coalesce(F.col("lead_name2"), F.lit("")).isin("Platinum", "Gold", "Silver", "New Door")
sale = sale.withColumns({
    "sub_class_description": F.when(shifted, F.col("lead_name2")).otherwise(F.col("sub_class_description")),
    "lead_name2": F.when(shifted, None).otherwise(F.col("lead_name2")),
    "purchase_type_description": F.when(F.upper("purchase_type_description") == "CONS", "CONS").otherwise(F.col("purchase_type_description")),
    "discount_no_discount": F.when(F.col("discount_no_discount") == "Non Discount", "No Discount").otherwise(F.col("discount_no_discount")),
})
sale = to_day(sale, "billing_date", "yyyy-MM-dd")
sale = to_number(sale, ["mrp_value", "discount", "rrp", "tax", "not", "cogs", "gross_margin", "mrp2", "asp"])
sale = to_number(sale, ["quantity"], "int")
save(latest_file(sale, "billing_date"), "sale")

# COMMAND ----------

# SOH: one stock snapshot per file date
soh = read_bronze("soh").drop("secondary_desc", "discount_no_discount", "ean_id2")   # empty or unusable
soh = to_number(soh, ["unit_mrp", "mrp_value"])
soh = to_number(soh, ["soh_qty", "stock_age_days"], "int")
soh = soh.withColumn("snapshot_date", F.col("_file_date"))
save(latest_file(soh, "snapshot_date"), "soh")

# COMMAND ----------

# DISPATCH
disp = read_bronze("dispatch").drop("ship_co_nm", "ship_city", "ship_zip", "recip_co_nm", "recip_city", "recip_zip", "remarks")
disp = to_day(disp, "ship_p_u_date", "dd-MM-yyyy")
disp = to_number(disp, ["nbr_of_pcs", "qty"], "int")
disp = to_number(disp, ["weight", "volumetrice_weight"])
save(latest_file(disp, "ship_p_u_date"), "dispatch")

# COMMAND ----------

# CHECKS
display(spark.sql(f"""
SELECT 'sale' AS table_name, count(*) AS rows, sum(quantity) AS qty,
       count_if(billing_date IS NULL) AS bad_dates, count_if(sub_class_description IS NULL) AS missing_sub_class
FROM {CATALOG}.lf_silver.sale
UNION ALL
SELECT 'soh', count(*), sum(soh_qty), count_if(snapshot_date IS NULL), NULL FROM {CATALOG}.lf_silver.soh
UNION ALL
SELECT 'dispatch', count(*), sum(qty), count_if(ship_p_u_date IS NULL), NULL FROM {CATALOG}.lf_silver.dispatch
"""))

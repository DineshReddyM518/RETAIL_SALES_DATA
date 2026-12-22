# Databricks notebook source
# MAGIC %md
# MAGIC # Step 4: Gold tables for the dashboard

# COMMAND ----------

S, G = "workspace.lf_silver", "workspace.lf_gold"

def gold(name, query):
    spark.sql(f"CREATE OR REPLACE TABLE {G}.{name} AS {query}")
    print(name, spark.table(f"{G}.{name}").count())

# COMMAND ----------

# Dimensions
cols = "business_area AS store_code, store_name, area_name, region_name, district_name, store_type"
gold("dim_store", f"""
SELECT store_code, max(store_name) AS store_name, max(area_name) AS area_name, max(region_name) AS region_name,
       max(district_name) AS district_name, max(store_type) AS store_type
FROM (SELECT {cols} FROM {S}.sale
      UNION ALL SELECT {cols} FROM {S}.dispatch
      UNION ALL SELECT {cols.replace('business_area', 'site')} FROM {S}.soh)
GROUP BY store_code""")

gold("dim_item", f"""
SELECT item_description AS item, max(category) AS category, max(sub_category) AS sub_category,
       max(gender) AS gender, max(season) AS season
FROM (SELECT item_description, category, sub_category, gender, season FROM {S}.sale
      UNION ALL SELECT item_description, category, sub_category, gender, season FROM {S}.soh)
GROUP BY item_description""")

# COMMAND ----------

# Sales, Products and Manpower tabs
measures = """sum(quantity) AS qty, sum(mrp_value) AS mrp_value, sum(discount) AS discount,
       sum(`not`) AS net_of_tax, sum(gross_margin) AS gross_margin"""

gold("daily_sales", f"""
SELECT billing_date, business_area AS store_code, {measures}
FROM {S}.sale GROUP BY billing_date, business_area""")

gold("product_sales", f"""
SELECT date_trunc('MONTH', billing_date) AS month, business_area AS store_code, item_description AS item,
       category, sub_class_description AS sub_class, {measures}
FROM {S}.sale GROUP BY ALL""")

gold("manpower_sales", f"""
SELECT date_trunc('MONTH', billing_date) AS month, emp_name, business_area AS store_code, {measures}
FROM {S}.sale GROUP BY ALL""")

# COMMAND ----------

# SOH tab: latest snapshot only
latest = f"snapshot_date = (SELECT max(snapshot_date) FROM {S}.soh)"

gold("stock_current", f"""
SELECT snapshot_date, site AS store_code, item_description AS item, category, age_bucket,
       sum(soh_qty) AS soh_qty, sum(mrp_value) AS soh_mrp_value, max(stock_age_days) AS max_age_days
FROM {S}.soh WHERE {latest} GROUP BY ALL""")

# Sale vs SOH and Stock Movement tabs
gold("sale_vs_soh", f"""
WITH s AS (
  SELECT business_area AS store_code, item_description AS item, sum(quantity) AS sold_qty,
         sum(CASE WHEN datediff((SELECT max(billing_date) FROM {S}.sale), billing_date) < 30
                  THEN quantity ELSE 0 END) AS sold_30d
  FROM {S}.sale GROUP BY ALL),
h AS (
  SELECT store_code, item, sum(soh_qty) AS soh_qty FROM {G}.stock_current GROUP BY ALL),
j AS (
  SELECT store_code, item, coalesce(sold_qty, 0) AS sold_qty, coalesce(sold_30d, 0) AS sold_30d,
         coalesce(soh_qty, 0) AS soh_qty
  FROM s FULL OUTER JOIN h USING (store_code, item))
SELECT *, round(100 * sold_qty / nullif(sold_qty + soh_qty, 0), 1) AS sell_through_pct,
       CASE WHEN soh_qty > 0 AND sold_30d <= 0 THEN 'No sale in 30 days'
            WHEN soh_qty <= 0 AND sold_30d > 0 THEN 'Out of stock'
            ELSE 'Other' END AS movement
FROM j""")

# Dispatch tab
gold("dispatch_vs_sale", f"""
WITH d AS (
  SELECT date_trunc('MONTH', ship_p_u_date) AS month, business_area AS store_code, sum(qty) AS dispatch_qty
  FROM {S}.dispatch GROUP BY ALL),
s AS (
  SELECT date_trunc('MONTH', billing_date) AS month, business_area AS store_code, sum(quantity) AS sold_qty
  FROM {S}.sale GROUP BY ALL)
SELECT month, store_code, coalesce(dispatch_qty, 0) AS dispatch_qty, coalesce(sold_qty, 0) AS sold_qty
FROM d FULL OUTER JOIN s USING (month, store_code)""")

# COMMAND ----------

# CHECK: Gold totals must equal Silver totals (difference = 0)
display(spark.sql(f"""
SELECT 'sales qty' AS check_name, (SELECT sum(quantity) FROM {S}.sale) AS silver, (SELECT sum(qty) FROM {G}.daily_sales) AS gold
UNION ALL SELECT 'stock qty', (SELECT sum(soh_qty) FROM {S}.soh WHERE {latest}), (SELECT sum(soh_qty) FROM {G}.sale_vs_soh)
UNION ALL SELECT 'dispatch qty', (SELECT sum(qty) FROM {S}.dispatch), (SELECT sum(dispatch_qty) FROM {G}.dispatch_vs_sale)
""").selectExpr("*", "silver - gold AS difference"))

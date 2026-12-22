
## 1. What the project does

Each day, new Sale, Stock on Hand (SOH) and Dispatch files arrive. Databricks stores them, cleans them, joins them and refreshes the dashboard.

```
Daily CSV files
   → Data lake (Unity Catalog Volume)
   → Bronze (raw copy)
   → Silver (cleaned)
   → Gold (business tables)
   → Dashboard
```

## 2. Your source data

| File | Rows | What it holds | Totals |
|---|---|---|---|
| Sale | 74,230 | Sales from 1 Jan to 13 Dec 2026, 88 stores | 75,025 units, ₹3.56 crore (`NOT` column) |
| SOH | 46,508 | Current stock, 91 sites | 90,099 units, ₹4.51 crore at MRP |
| Dispatch | 604 | Shipments to stores | 1,20,725 units |

The files connect on **store code** (`Business Area` in Sale and Dispatch, `SITE` in SOH) and on **item** (`ITEM_DESCRIPTION` in Sale and SOH).

The project plan mentions customers, orders and payments. Your files don't have these, so we will design around Sale, SOH and Dispatch.

## 3. The layers

**Bronze:** load each file as it is, adding the file name and load date. You can always go back to the original.

**Silver:** fix the problems I found:
- In 3,916 sale rows, `Sub Class Description` is empty and its value appears to be in `LEAD_NAME2`.
- Some amounts are text with commas (`1,259.06`).
- `MRP2` and `ASP` contain `#DIV/0!` in 19 rows.
- The same value is spelled differently (`Cons`/`CONS`, `No Discount`/`Non Discount`).
- In SOH, `EAN_ID2` has the same rounded number in every row, so it can't identify items. Excel format is the likely cause.
- Column names with spaces and symbols need renaming.

**Gold:** tables ready for reporting:
- `fact_sales`, `fact_stock`, `fact_dispatch`
- `dim_store`, `dim_item`, `dim_date`
- Summaries such as daily sales, sale vs stock, stock ageing and dispatch vs sale

**Dashboard:** rebuild your tabs (Sales, Products, Manpower, SOH, Sale vs SOH, Stock Movement, Dispatch) in Databricks AI/BI.

## 4. Daily loading rules

- **Sale:** I see no invoice number, so on reload we replace the data for each billing date. This avoids double counting, provided each file has the full day.
- **SOH:** it has no date column. We will take the date from the file name, for example `soh_2026-12-22.csv`, and keep each day's stock history.
- **Dispatch:** update using the tracking number plus store code, after checking that this pair is unique.

## 5. Things to confirm with SJPL

- **Sales value:** the `NOT` total equals MRP minus tax, **without subtracting discount**. `Gross Margin` does subtract it. Ask which figure is the official sales value.
- **Daily export:** will they send only the day's sales, or the full year each time?

## 6. Before you upload

Databricks Free Edition is good for learning, but it is [not for commercial use](https://docs.databricks.com/gcp/en/getting-started/free-edition-limitations.md), and Databricks [reserves the right to train on your data](https://docs.databricks.com/gcp/en/getting-started/free-trial-vs-free-edition). For practice, **mask employee names, store names, tracking numbers and cost figures**, and get SJPL's permission. For real company work, use a paid Azure Databricks workspace.

## 7. Implementation steps

1. Mask the data and set up the catalog, schemas and Volume
2. Load Bronze
3. Clean into Silver
4. Build Gold and match the totals with your source files
5. Build the dashboard
6. Schedule the daily job
7. Document it and hand it over

**Shall we start with step 1?** I'll give you a script to mask the files and the Databricks notebook code for the setup.

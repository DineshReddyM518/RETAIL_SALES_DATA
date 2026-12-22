LF Retail Data Pipeline: Handover
Prepared for SJPL by Dinesh Reddy · 22 December 2026 · Status: practice build, not yet live
Purpose
The pipeline takes the daily Sale, Stock on Hand (SOH) and Dispatch files, stores and cleans them in Databricks, and shows the results in a dashboard that can be emailed each morning.
How data flows
CSV files → Unity Catalog Volume → Bronze → Silver → Gold → LF_Retail dashboard and SQL reports
Layer	Location	Contents
Landing	workspace.lf_landing.files	Uploaded CSVs in sale, soh and dispatch folders
Bronze	workspace.lf_bronze	Data as received, with file name, file date and load time
Silver	workspace.lf_silver	Cleaned and typed sale, soh, dispatch
Gold	workspace.lf_gold	Reporting tables for the dashboard
Notebooks and reports
Item	What it does
mask_files.py	Masks files on a PC before practice uploads
01_setup	Creates schemas, Volume and folders (run once)
02_bronze	Loads only new files
03_silver	Cleans the data
04_gold	Builds reporting tables
LF_Retail dashboard	Sales, Products, Manpower, SOH, Sale vs SOH, Stock Movement, Dispatch
Query notebooks 01 to 04	On-demand Sale, SOH, Dispatch and combined reports
The notebooks are in the Retail_SJPL_DB workspace folder.
Daily job
Job LF_Retail_Daily runs bronze → silver → gold → dashboard. A successful run took about 3 minutes.
Setting	Required value
Schedule	Daily 09:15, Asia/Kolkata, so the email arrives by 09:30
Triggers	Daily schedule only; no table-update trigger
Failure alert	Email to the job owner
Dashboard subscriber	Job owner, notifications not paused
Daily routine
1.	Export the Sale, SOH and Dispatch files.
2.	For practice, mask them: python mask_files.py SALE.csv SOH.csv DISPATCH.csv YYYY-MM-DD. Keep mask_map.json private and reuse it every day.
3.	Upload each file to its folder before 09:15, with the date in the name, for example sale_2026-12-23.csv.
4.	After the run, check that all four tasks are green and the dashboard shows the new data.
A green run does not prove that new files arrived. Without an upload, the job succeeds with old data.
Loading rules
•	File names: each needs a date as YYYY-MM-DD. A file name already loaded is skipped, even if its content changed.
•	Sale: for each billing date, the newest file wins. A file must contain all rows for every date it includes.
•	SOH: each file is a full stock snapshot, dated from its name.
•	Dispatch: for each ship date, the newest file wins.
New-data test
☐ Upload the three new files and run the job.
☐ All four tasks succeed.
☐ Bronze row counts rise by the number of rows in each new file.
☐ The latest sales date and SOH snapshot date move forward.
☐ Sales for dates already loaded are not doubled.
☐ Sale and dispatch quantities match the source files.
☐ The dashboard email arrives.
Troubleshooting
Problem	What to do
Error about a file with no date	Rename or remove the file, then run again
CAST_INVALID_INPUT in Bronze	Check the file names and use the current 02_bronze
Corrected file not loaded	Upload it under a new name with a later date; for SOH, this creates a new snapshot date
Figures look old	Check that the new files were uploaded
No email	Check subscribers, paused notifications and the spam folder
Open items before going live
☐ Replace the data now in Databricks with masked files. Its totals match the original figures, so it appears to be unmasked.
☐ Move real company data to a paid Azure Databricks workspace. Free Edition is not for commercial use.
☐ Confirm the official sales value. NOT is MRP minus tax and does not subtract discount.
☐ Confirm the Sell-through and 30-day no-sale definitions with the business.
☐ Decide who owns the daily upload and who covers for that person.

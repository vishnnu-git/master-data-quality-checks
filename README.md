# Commercial Master Data Quality Checks (FMCG sample data)

A portfolio project that shows day-to-day data steward work on commercial data:
product, customer and pricing master data, a retailer item mapping table and
weekly sell-out (POS) data. All company, brand and retailer names are invented
sample data, not real company data.

## What it does

1. `make_sample_data.py` creates five CSV files in `data/` with realistic data
   quality problems built in (missing EANs, duplicate products, a wrong
   product hierarchy, a non-standard brand spelling, a missing parent customer,
   a promo price above list price, unmapped retailer item codes, negative units,
   duplicate loads and an outlier spike).
2. `data_quality_checks.py` runs rule-based checks and writes
   `output/data_quality_report.xlsx` with three sheets:
   - **Quality metrics**: records, records with issues, % passing and field completeness per table.
   - **Defects by rule**: defect counts per domain, rule and severity.
   - **Defect log**: one row per issue with record key, rule, field, value,
     severity, suggested fix, data owner and status (Open), ready for remediation.

## Checks covered

| Dimension | Examples |
|---|---|
| Completeness | Mandatory fields such as EAN, region, list price and sell-out value |
| Uniqueness | Duplicate EANs, duplicate VAT ids, duplicate products under new SKU ids, duplicate sell-out loads |
| Validity | Channel values outside the agreed list, end date before start date, negative units |
| Consistency | Non-standard brand spelling |
| Hierarchy | Subcategory under the wrong category, parent customer that doesn't exist |
| Mapping | Retailer codes pointing to missing SKUs or to several SKUs, sell-out codes with no mapping |
| Business rules | Promo price must be below list price; every active SKU needs a price |
| Outliers | Units above Q3 + 3 × IQR |

## How to run

```bash
pip install pandas openpyxl
python make_sample_data.py
python data_quality_checks.py
```

## Put it on GitHub

Create a new public repository (for example `master-data-quality-checks`),
upload these files and the `data/` and `output/` folders, and add the link to
your CV and LinkedIn.

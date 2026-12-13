"""Runs data quality checks on commercial master data and sell-out data,
then writes a defect log and quality metrics to Excel.
Usage: python data_quality_checks.py   (reads ./data, writes ./output)"""
from pathlib import Path
import pandas as pd

BASE = Path(__file__).parent
DATA, OUT = BASE / "data", BASE / "output"
OUT.mkdir(exist_ok=True)
read = lambda f: pd.read_csv(DATA / f, dtype=str, keep_default_na=False)
prod, cust, price = read("product_master.csv"), read("customer_master.csv"), read("price_list.csv")
mapp, sell = read("retailer_item_mapping.csv"), read("sellout_weekly.csv")

defects = []
def log(domain, table, key, rule, field, value, severity, fix, owner):
    defects.append(dict(domain=domain, table=table, record_key=key, rule=rule, field=field,
                        value=value, severity=severity, suggested_fix=fix, data_owner=owner, status="Open"))

def completeness(df, table, domain, key, fields, owner):
    for f in fields:
        for _, r in df[df[f].str.strip() == ""].iterrows():
            log(domain, table, r[key], "Completeness: mandatory field is empty", f, "", "High",
                f"Fill {f} from the source system", owner)

def uniqueness(df, table, domain, key, field, owner, sev="High"):
    d = df[(df[field] != "") & df.duplicated(field, keep=False)]
    for _, r in d.iterrows():
        log(domain, table, r[key], "Uniqueness: value used by more than one record", field, r[field], sev,
            "Confirm the correct record and merge or correct the duplicate", owner)

# ---------- Product master ----------
completeness(prod, "product_master", "Product", "sku_id", ["ean", "sku_name", "brand", "category"], "Product Data Owner")
uniqueness(prod, "product_master", "Product", "sku_id", "ean", "Product Data Owner")
dup = prod[prod.duplicated(["sku_name", "brand", "subcategory"], keep=False)]
for _, r in dup.iterrows():
    log("Product", "product_master", r.sku_id, "Duplicate product under a different SKU id", "sku_name", r.sku_name,
        "High", "Keep one SKU id and retire the other", "Product Data Owner")
# Hierarchy: each subcategory must sit under one category (most common one is taken as the standard)
std_cat = prod.groupby("subcategory")["category"].agg(lambda s: s.mode()[0])
for _, r in prod.iterrows():
    if r.category != std_cat[r.subcategory]:
        log("Product", "product_master", r.sku_id, "Hierarchy: subcategory mapped to the wrong category", "category",
            r.category, "High", f"Change category to '{std_cat[r.subcategory]}'", "Product Data Owner")
# Brand names must match the standard spelling
std_brand = {b.lower(): b for b in prod.brand.value_counts().index[::-1]}
for _, r in prod.iterrows():
    if r.brand != std_brand[r.brand.lower()]:
        log("Product", "product_master", r.sku_id, "Consistency: non-standard brand spelling", "brand", r.brand,
            "Medium", f"Use '{std_brand[r.brand.lower()]}'", "Product Data Owner")

# ---------- Customer master ----------
completeness(cust, "customer_master", "Customer", "customer_id", ["customer_name", "channel", "region", "vat_id"], "Customer Data Owner")
uniqueness(cust, "customer_master", "Customer", "customer_id", "vat_id", "Customer Data Owner")
valid_channels = {"Hypermarket", "Supermarket", "Pharmacy", "Traditional Trade", "E-commerce"}
for _, r in cust[~cust.channel.isin(valid_channels)].iterrows():
    log("Customer", "customer_master", r.customer_id, "Validity: channel not in the agreed list", "channel",
        repr(r.channel), "Medium", "Pick a value from the channel list", "Customer Data Owner")
for _, r in cust[~cust.parent_customer.isin(cust.customer_name)].iterrows():
    log("Customer", "customer_master", r.customer_id, "Hierarchy: parent customer does not exist", "parent_customer",
        r.parent_customer, "High", "Map to an existing parent customer", "Customer Data Owner")

# ---------- Pricing ----------
completeness(price, "price_list", "Pricing", "sku_id", ["list_price_pln", "promo_price_pln"], "Pricing Data Owner")
p = price[(price.list_price_pln != "") & (price.promo_price_pln != "")]
for _, r in p[p.promo_price_pln.astype(float) > p.list_price_pln.astype(float)].iterrows():
    log("Pricing", "price_list", r.sku_id, "Business rule: promo price must be below list price", "promo_price_pln",
        r.promo_price_pln, "High", "Check the promo price with the pricing team", "Pricing Data Owner")
for _, r in price[price.valid_to < price.valid_from].iterrows():
    log("Pricing", "price_list", r.sku_id, "Validity: end date is before start date", "valid_to", r.valid_to,
        "Medium", "Correct the validity period", "Pricing Data Owner")
for s in sorted(set(prod[prod.status == "Active"].sku_id) - set(price.sku_id)):
    log("Pricing", "price_list", s, "Completeness: active SKU has no price", "sku_id", s, "High",
        "Add a price for the SKU", "Pricing Data Owner")

# ---------- Retailer item mapping ----------
for _, r in mapp[~mapp.sku_id.isin(prod.sku_id)].iterrows():
    log("Mapping", "retailer_item_mapping", r.retailer_item_code, "Mapping: points to a SKU that does not exist",
        "sku_id", r.sku_id, "High", "Re-map the retailer code to a valid SKU", "Customer Data Owner")
multi = mapp.groupby(["retailer", "retailer_item_code"]).sku_id.nunique()
for (ret, code), k in multi[multi > 1].items():
    log("Mapping", "retailer_item_mapping", code, "Mapping: one retailer code mapped to several SKUs", "sku_id",
        f"{k} SKUs ({ret})", "High", "Keep one mapping per retailer code", "Customer Data Owner")

# ---------- Sell-out (POS) ----------
key = sell.week_start + "|" + sell.retailer + "|" + sell.retailer_item_code
sell = sell.assign(row_key=key)
mapped = set(zip(mapp.retailer, mapp.retailer_item_code))
for _, r in sell[[(a, b) not in mapped for a, b in zip(sell.retailer, sell.retailer_item_code)]].iterrows():
    log("Sell-out", "sellout_weekly", r.row_key, "Mapping: retailer item code not mapped to any SKU",
        "retailer_item_code", r.retailer_item_code, "High", "Add the code to the item mapping table", "Customer Data Owner")
for _, r in sell[sell.duplicated(["week_start", "retailer", "retailer_item_code"], keep="first")].iterrows():
    log("Sell-out", "sellout_weekly", r.row_key, "Uniqueness: duplicate row for the same week, retailer and item",
        "row", "", "Medium", "Remove the duplicate load", "Sell-out Data Provider")
completeness(sell, "sellout_weekly", "Sell-out", "row_key", ["units", "value_pln"], "Sell-out Data Provider")
units = pd.to_numeric(sell.units, errors="coerce")
for _, r in sell[units < 0].iterrows():
    log("Sell-out", "sellout_weekly", r.row_key, "Validity: negative units", "units", r.units, "High",
        "Ask the data provider to confirm or correct", "Sell-out Data Provider")
q1, q3 = units.quantile([.25, .75]); limit = q3 + 3 * (q3 - q1)
for _, r in sell[units > limit].iterrows():
    log("Sell-out", "sellout_weekly", r.row_key, f"Outlier: units above {limit:.0f} (3x IQR rule)", "units", r.units,
        "Medium", "Check with the retailer whether the spike is real", "Sell-out Data Provider")

# ---------- Outputs ----------
log_df = pd.DataFrame(defects)
log_df.insert(0, "defect_id", [f"DQ-{i:03d}" for i in range(1, len(log_df) + 1)])
tables = {"product_master": prod, "customer_master": cust, "price_list": price,
          "retailer_item_mapping": mapp, "sellout_weekly": sell}
metrics = []
for t, df in tables.items():
    bad = log_df[log_df.table == t].record_key.nunique()
    filled = (df.drop(columns=["row_key"], errors="ignore") != "").mean().mean()
    metrics.append({"table": t, "records": len(df), "records_with_issues": bad,
                    "records_passing_%": round(100 * (1 - bad / len(df)), 1),
                    "field_completeness_%": round(100 * filled, 1)})
metrics = pd.DataFrame(metrics)
by_rule = log_df.groupby(["domain", "rule", "severity"]).size().reset_index(name="defects")
with pd.ExcelWriter(OUT / "data_quality_report.xlsx", engine="openpyxl") as xl:
    metrics.to_excel(xl, sheet_name="Quality metrics", index=False)
    by_rule.to_excel(xl, sheet_name="Defects by rule", index=False)
    log_df.to_excel(xl, sheet_name="Defect log", index=False)
    for ws in xl.book.worksheets:
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(60, max(len(str(c.value or "")) for c in col) + 2)
        ws.freeze_panes = "A2"
print(metrics.to_string(index=False))
print(f"\n{len(log_df)} defects logged -> {OUT / 'data_quality_report.xlsx'}")
print(by_rule.to_string(index=False))

"""Creates sample FMCG commercial data (product master, customer master,
price list, retailer item mapping and weekly sell-out) with realistic data
quality problems built in. All names are invented; this is not real company data."""
import random, csv, datetime as dt
from pathlib import Path
random.seed(42)
OUT = Path(__file__).parent / "data"; OUT.mkdir(exist_ok=True)

def write(name, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

# Product hierarchy: Category > Subcategory > Brand > SKU
H = {"Oral Care": {"Toothpaste": ["BrightDent", "GumShield"], "Toothbrush": ["BrightDent"]},
     "Pain Relief": {"Tablets": ["Calmex"], "Gel": ["Calmex", "FlexiRub"]},
     "Vitamins": {"Multivitamin": ["VitaDay"], "Vitamin C": ["VitaDay"]}}
packs = ["50 ml", "75 ml", "100 ml", "12 pcs", "24 pcs", "30 tabs", "60 tabs", "1 pc"]
products, n = [], 1
for cat, subs in H.items():
    for sub, brands in subs.items():
        for b in brands:
            for pack in random.sample(packs, random.randint(3, 5)):
                products.append({"sku_id": f"SKU{n:04d}", "ean": str(5900000000000 + n * 7),
                    "sku_name": f"{b} {sub} {pack}", "brand": b,
                    "subcategory": sub, "category": cat, "status": "Active",
                    "launch_date": str(dt.date(2023, 1, 1) + dt.timedelta(days=random.randint(0, 900)))})
                n += 1
# Inject product master issues
products[3]["ean"] = ""                                   # missing EAN
products[7]["category"] = "Vitamins"                      # wrong hierarchy (Toothpaste under Vitamins)
products[12]["brand"] = "brightdent"                      # inconsistent brand spelling
products[15]["ean"] = products[16]["ean"]                 # duplicate EAN
products[20]["status"] = "Discontinued"
products.append(dict(products[5], sku_id=f"SKU{n:04d}"))  # duplicate product with new id
write("product_master.csv", products)

retailers = ["Hyper One", "Daily Mart", "PharmaPlus", "Corner Shop Co", "eShop Health"]
regions = ["Mazowieckie", "Wielkopolskie", "Malopolskie", "Pomorskie", "Slaskie"]
customers = [{"customer_id": f"C{i:03d}", "customer_name": r, "channel": ch, "region": random.choice(regions),
              "parent_customer": r.split(" Store")[0], "vat_id": f"PL{random.randint(10**9, 10**10-1)}"}
             for i, (r, ch) in enumerate(zip(retailers + [f"{r} Store {k}" for r in retailers[:3] for k in (1, 2)],
                 ["Hypermarket", "Supermarket", "Pharmacy", "Traditional Trade", "E-commerce"] + ["Supermarket"] * 6), 1)]
customers[2]["region"] = ""                               # missing region
customers[8]["vat_id"] = customers[1]["vat_id"]           # duplicate VAT id
customers[9]["channel"] = "Pharmacy "                     # trailing space / non-standard value
customers[10]["parent_customer"] = "Hyper 1"              # parent not in customer master
write("customer_master.csv", customers)

prices = []
for p in products[:-1]:
    base = round(random.uniform(6, 45), 2)
    prices.append({"sku_id": p["sku_id"], "list_price_pln": base, "promo_price_pln": round(base * random.uniform(0.7, 0.9), 2),
                   "valid_from": "2026-01-01", "valid_to": "2026-12-31"})
prices[4]["promo_price_pln"] = prices[4]["list_price_pln"] + 3   # promo above list price
prices[9]["list_price_pln"] = ""                                 # missing price
prices[11]["valid_to"] = "2025-12-31"                            # end date before start
write("price_list.csv", prices)

# Retailer item codes mapped to our SKUs (like a sell-out/POS feed would use)
mapping = [{"retailer": r, "retailer_item_code": f"{r[:3].upper()}-{random.randint(10000, 99999)}", "sku_id": p["sku_id"]}
           for r in retailers for p in random.sample(products[:-1], 18)]
mapping[5]["sku_id"] = "SKU9999"                                 # maps to a SKU that doesn't exist
mapping.append(dict(mapping[10], sku_id=products[0]["sku_id"]))  # one retailer code mapped to two SKUs
write("retailer_item_mapping.csv", mapping)

sellout, start = [], dt.date(2026, 9, 7)
for w in range(12):
    for m in random.sample(mapping[:-1], 40):
        units = random.randint(0, 400)
        sellout.append({"week_start": str(start + dt.timedelta(weeks=w)), "retailer": m["retailer"],
                        "retailer_item_code": m["retailer_item_code"], "units": units,
                        "value_pln": round(units * random.uniform(8, 40), 2)})
sellout[3]["retailer_item_code"] = "UNKNOWN-123"                 # unmapped item
sellout[8]["units"] = -15                                        # negative units
sellout[14]["value_pln"] = ""                                    # missing value
sellout.append(dict(sellout[20]))                                # duplicate row
sellout[30]["units"] = 25000                                     # outlier spike
write("sellout_weekly.csv", sellout)
print("Sample data written to", OUT)

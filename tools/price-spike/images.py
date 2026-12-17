"""One-off spike: how many of the usual store's barcodes have a picture on Open Food Facts?"""

import json
import os
import random
import time
import urllib.error
import urllib.request

import analyze

random.seed(17)
path = next(p for p in analyze.files(r"^pricefull") if "-028-" in p and "7290103152017" in p)
root, _ = analyze.load(path)
codes = [
    (i["itemcode"], i.get("itemname", ""))
    for i in analyze.records(root, "itemcode")
    if len(i.get("itemcode", "")) >= 12 and not i["itemcode"].startswith("7290000")
]
sample = random.sample(codes, 150)
found = pictured = 0
for code, name in sample:
    url = f"https://world.openfoodfacts.org/api/v2/product/{code}?fields=image_front_url,product_name"
    req = urllib.request.Request(url, headers={"User-Agent": "price-spike/0.1 (one-off coverage check)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        data = {"status": 0, "error": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001 - spike
        data = {"status": 0, "error": str(e)}
    hit = data.get("status") == 1
    img = hit and bool(data.get("product", {}).get("image_front_url"))
    found += hit
    pictured += img
    print(f"IMG {code} found={hit} image={img} err={data.get('error')} {name}")
    time.sleep(4.5)  # Open Food Facts allows 15 product reads a minute
print(f"IMAGES sample={len(sample)} on_off={found} with_front_image={pictured} of {len(codes)} barcoded items")

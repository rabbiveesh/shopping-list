"""One-off spike: summarise downloaded price-transparency files into the job log.

  analyze.py stores  -> Jerusalem branches of every chain, and a STORES= line
  analyze.py prices  -> per store: file sizes, item counts, promo shapes
"""

import collections
import gzip
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

JERUSALEM = ("ירושלים", "jerusalem", "3000")


def files(pattern):
    for root, _, names in os.walk("dumps"):
        for name in names:
            if re.search(pattern, name, re.I):
                yield os.path.join(root, name)


def load(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    elif data[:2] == b"PK":
        with zipfile.ZipFile(path) as z:
            data = z.read(z.namelist()[0])
    return ET.fromstring(data), len(data)


def lower(tag):
    return tag.split("}")[-1].lower()


def records(root, key):
    """Elements that have a direct child named `key` (case-insensitive)."""
    for el in root.iter():
        kids = {lower(c.tag): (c.text or "").strip() for c in el}
        if key in kids:
            yield kids


def chain_of(path):
    return path.split(os.sep)[1]


def stores():
    picked = []
    latest = {}
    for path in sorted(files(r"^stores.*\.(xml|gz)$")):
        latest[chain_of(path)] = path  # names end in a timestamp, so last is newest
    for path in latest.values():
        try:
            root, _ = load(path)
        except Exception as e:  # noqa: BLE001 - spike: report and go on
            print(f"!! {path}: {e}")
            continue
        chain = chain_of(path)
        n = 0
        for s in records(root, "storeid"):
            n += 1
            text = " ".join(s.values()).lower()
            if any(j in text for j in JERUSALEM):
                name = s.get("storename", "")
                addr = s.get("address", "")
                city = s.get("city", "")
                print(f"JLM {chain} {s['storeid']} | {name} | {addr} | {city}")
                picked.append(f"{chain}:{s['storeid']}")
        print(f"## {chain}: {n} stores in {os.path.basename(path)}")
    print("STORES=" + ",".join(sorted(set(picked))))


def prices():
    sizes = collections.defaultdict(int)
    for path in files(r"price|promo"):
        sizes[chain_of(path)] += os.path.getsize(path)
    for chain, size in sorted(sizes.items()):
        print(f"## {chain}: {size / 1e6:.1f} MB of price+promo files on disk")
    for path in sorted(files(r"^pricefull")):
        try:
            root, raw = load(path)
        except Exception as e:  # noqa: BLE001
            print(f"!! {path}: {e}")
            continue
        items = list(records(root, "itemcode"))
        weighted = sum(1 for i in items if i.get("bisweighted") == "1")
        internal = sum(1 for i in items if len(i.get("itemcode", "")) < 8 or i.get("itemcode", "").startswith("7290000"))
        print(
            f"PRICE {chain_of(path)} {os.path.basename(path)} gz={os.path.getsize(path)} xml={raw}"
            f" items={len(items)} weighted={weighted} internal_codes={internal}"
        )
    for path in sorted(files(r"^promofull")):
        try:
            root, raw = load(path)
        except Exception as e:  # noqa: BLE001
            print(f"!! {path}: {e}")
            continue
        promos = list(root.iter())
        promos = [p for p in promos if lower(p.tag) == "promotion"]
        reward, club, minq, coupon, total, sizes_ = (collections.Counter() for _ in range(6))
        for p in promos:
            flat = {lower(e.tag): (e.text or "").strip() for e in p.iter()}
            reward[flat.get("rewardtype")] += 1
            club[flat.get("clubid")] += 1
            minq[flat.get("minqty")] += 1
            coupon[flat.get("additionaliscoupon")] += 1
            total[flat.get("additionalistotal")] += 1
            sizes_[min(sum(1 for e in p.iter() if lower(e.tag) == "itemcode"), 50)] += 1
        print(
            f"PROMO {chain_of(path)} {os.path.basename(path)} gz={os.path.getsize(path)} xml={raw}"
            f" promos={len(promos)} reward={dict(reward)} club={dict(club)}"
            f" minqty_top={minq.most_common(5)} coupon={dict(coupon)} total={dict(total)}"
            f" items_per_promo_top={sizes_.most_common(6)}"
        )
        for p in promos[:3]:
            d = next((e.text for e in p.iter() if lower(e.tag) == "promotiondescription"), "")
            print(f"   e.g. {d}")



def overlap():
    """How many of the usual store's barcoded items each other store also sells, and cheaper?"""
    stocks = {}
    for path in sorted(files(r"^pricefull")):
        root, _ = load(path)
        key = f"{chain_of(path)}-{os.path.basename(path).split('-')[-2]}"
        prices = {}
        for i in records(root, "itemcode"):
            code = i.get("itemcode", "")
            if len(code) >= 12 and not code.startswith("7290000") and i.get("bisweighted") != "1":
                try:
                    prices[code] = float(i.get("itemprice", "nan"))
                except ValueError:
                    pass
        stocks[key] = prices
    home = next(k for k in stocks if k.startswith("Osherad-028"))
    base = stocks[home]
    print(f"OVERLAP base {home}: {len(base)} barcoded items")
    for key, prices in sorted(stocks.items()):
        common = base.keys() & prices.keys()
        cheaper = sum(1 for c in common if prices[c] < base[c] - 0.005)
        dearer = sum(1 for c in common if prices[c] > base[c] + 0.005)
        ratio = sum(prices[c] for c in common) / max(sum(base[c] for c in common), 0.01)
        print(
            f"OVERLAP {key}: {len(prices)} items, {len(common)} shared with base,"
            f" cheaper={cheaper} dearer={dearer} basket_ratio={ratio:.3f}"
        )


if __name__ == "__main__":
    {"stores": stores, "prices": prices, "overlap": overlap}[sys.argv[1]]()

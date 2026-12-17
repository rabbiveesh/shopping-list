"""One-off spike: download chains' public price-transparency files.

Phase "stores": the Stores file of every chain reachable from GitHub runners.
Phase "prices": PriceFull and PromoFull for the store ids listed in STORES
(format "CHAIN:storeid,CHAIN:storeid"), plus every store of CHAINS_ALL.
Not app code: findings go into docs, then this goes away.
"""

import os
import sys

from il_supermarket_scarper import ScarpingTask
from il_supermarket_scarper.utils import _now
from il_supermarket_scarper.utils.files.file_types import FileTypesFilters

REACHABLE = [
    "BAREKET", "CITY_MARKET_KIRYATGAT", "CITY_MARKET_SHOPS", "DOR_ALON",
    "FRESH_MARKET_AND_SUPER_DOSH", "GOOD_PHARM", "KESHET", "KING_STORE",
    "MAAYAN_2000", "MESHMAT_YOSEF_1", "MESHMAT_YOSEF_2", "OSHER_AD",
    "POLIZER", "RAMI_LEVY", "SALACH_DABACH", "SHEFA_BARCART_ASHEM",
    "SHUFERSAL", "SHUK_AHIR", "STOP_MARKET", "SUPER_SAPIR", "SUPER_YUDA",
    "TIV_TAAM", "WOLT", "YELLOW", "YOHANANOF", "ZOL_VEBEGADOL",
]


def run(chains, types, regex=None, limit=None, when_date=None):
    task = ScarpingTask(
        enabled_scrapers=chains,
        files_types=types,
        file_name_regex=regex,
        multiprocessing=4,
        timeout_in_seconds=15 * 60,
    )
    task.start(limit=limit, when_date=when_date)
    task.join()


def main(phase):
    if phase == "stores":
        run(REACHABLE, FileTypesFilters.only_store())
        return
    full = FileTypesFilters.all_full_files()
    for chain in filter(None, os.environ.get("CHAINS_ALL", "").split(",")):
        run([chain], full, when_date=_now())
    by_chain = {}
    for pair in filter(None, os.environ.get("STORES", "").replace(" ", "").split(",")):
        chain, store = pair.split(":")
        by_chain.setdefault(chain, []).append(store)
    for chain, stores in by_chain.items():
        # File names look like PriceFull<chain id>-<store id>-<date>.
        regex = "-(" + "|".join(f"0*{int(s)}" for s in stores) + ")-"
        run([chain], full, regex=regex, when_date=_now())


if __name__ == "__main__":
    main(sys.argv[1])

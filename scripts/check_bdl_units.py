"""Porównuje identyfikatory BDL z config/geo_crosswalk.csv z API:  python -m scripts.check_bdl_units"""
import json
import sys
from urllib.request import urlopen

from warehouse.catalog import read_config

URL = "https://bdl.stat.gov.pl/api/v1/units?level=2&page-size=100&format=json&lang=pl"


def main() -> None:
    with urlopen(URL, timeout=30) as response:
        api = {u["id"]: u["name"].lower() for u in json.load(response)["results"]}
    geo = read_config("dim_geo")
    names = dict(zip(geo["geo_id"], geo["name_pl"]))
    xw = read_config("geo_crosswalk")
    ours = {r.source_code: names[r.geo_id] for r in xw.itertuples()
            if r.source == "bdl" and r.geo_id.startswith("WOJ_")}
    if ours != api:
        print("RÓŻNICE:", sorted(set(ours.items()) ^ set(api.items())))
        sys.exit(1)
    print(f"OK: {len(ours)} województw zgodnych z BDL")


if __name__ == "__main__":
    main()

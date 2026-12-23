import requests
url = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/demo_r_d2jan"
js = requests.get(url, params={"format": "JSON", "lang": "EN", "sex": "T", "age": "TOTAL", "lastTimePeriod": 1}, timeout=120).json()
cat = js["dimension"]["geo"]["category"]
pl = {k: cat["label"][k] for k in cat["index"] if k.startswith("PL")}
for k, v in sorted(pl.items()):
    print(k, len(k) - 2, v)  # długość kodu: 2 = kraj, 3 = NUTS1, 4 = NUTS2
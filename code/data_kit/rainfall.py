"""Daily rainfall per patch for Module 3 (Data Kit v2, decision D-28).

Source: ERA5 reanalysis daily precipitation via the Open-Meteo archive API (no account needed).
Each patch is mapped to the ERA5 grid cell (0.25 deg) containing its centre; one request per batch
of cells; raw responses are cached in dataset/external/era5/ (not committed).

    .venv/bin/python code/data_kit/rainfall.py
Output: outputs/rain.parquet  (patch, date, rain_mm, cell_lat, cell_lon)

Past-only note (D-28): rain_mm on date d is the total for the whole UTC day d, which includes hours
after a radar pass on that day. For a pass on day d, use rain dated <= d-1 (strict), or document
the same-day exception.
"""

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from pastis_starter import DATA, OUT

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "dataset" / "external" / "era5"
API = "https://archive-api.open-meteo.com/v1/archive"
START, END = "2018-09-01", "2019-12-31"
GRID = 0.25
BATCH = 10


def patch_cells():
    g = gpd.read_file(DATA / "metadata.geojson", columns=["ID_PATCH"])
    c = g.geometry.centroid.to_crs(4326)          # centroid in metres (EPSG:2154), then to degrees
    df = pd.DataFrame({"patch": g.ID_PATCH.astype(int), "lat": c.y, "lon": c.x})
    df["cell_lat"] = (np.round(df.lat / GRID) * GRID).round(2)
    df["cell_lon"] = (np.round(df.lon / GRID) * GRID).round(2)
    return df


def fetch(cells):
    q = {"latitude": ",".join(f"{a:.2f}" for a, _ in cells), "longitude": ",".join(f"{b:.2f}" for _, b in cells),
         "start_date": START, "end_date": END, "daily": "precipitation_sum", "models": "era5", "timezone": "UTC"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "sarfill-datakit"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return data if isinstance(data, list) else [data]


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    pc = patch_cells()
    cells = sorted(set(zip(pc.cell_lat, pc.cell_lon)))
    print(f"{len(pc)} patches -> {len(cells)} ERA5 cells")
    frames = []
    for i in range(0, len(cells), BATCH):
        batch = cells[i:i + BATCH]
        path = CACHE / f"openmeteo_era5_{i // BATCH:03d}.json"
        if not path.exists():
            res = fetch(batch)
            path.write_text(json.dumps({"cells": batch, "responses": res}))
            time.sleep(1.0)
        saved = json.loads(path.read_text())
        for (la, lo), r in zip(saved["cells"], saved["responses"]):
            d = r["daily"]
            frames.append(pd.DataFrame({"cell_lat": la, "cell_lon": lo, "date": pd.to_datetime(d["time"]),
                                        "rain_mm": np.asarray(d["precipitation_sum"], dtype=float)}))
    rain = pd.concat(frames, ignore_index=True)
    out = pc[["patch", "cell_lat", "cell_lon"]].merge(rain, on=["cell_lat", "cell_lon"])
    out = out[["patch", "date", "rain_mm", "cell_lat", "cell_lon"]].sort_values(["patch", "date"])
    out.to_parquet(OUT / "rain.parquet", index=False)
    print(f"wrote outputs/rain.parquet: {len(out):,} rows, {out.rain_mm.isna().mean():.2%} missing, "
          f"mean {out.rain_mm.mean():.2f} mm/day")


if __name__ == "__main__":
    main()

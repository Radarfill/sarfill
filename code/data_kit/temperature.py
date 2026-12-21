"""Daily air temperature per patch (Data Kit v2, decision D-34). Same source, cells and caching as rainfall.py.

Source: ERA5 reanalysis daily 2 m temperature (mean, min, max) via the Open-Meteo archive API (no account needed).
elevation=nan turns off Open-Meteo's height correction, so the value is the plain 0.25 deg cell average.

    .venv/bin/python code/data_kit/temperature.py
Output: outputs/temperature.parquet  (patch, date, t_mean, t_min, t_max, cell_lat, cell_lon), degrees C

Past-only note: the value on date d covers the whole UTC day d, so on day d use dates <= d-1, as for rain (D-28).
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from pastis_starter import OUT
from rainfall import API, BATCH, CACHE, END, START, patch_cells

PAUSE = 40      # seconds between requests: long multi-cell requests count as many calls on the free tier
VARS = {"temperature_2m_mean": "t_mean", "temperature_2m_min": "t_min", "temperature_2m_max": "t_max"}


def fetch(cells):
    q = {"latitude": ",".join(f"{a:.2f}" for a, _ in cells), "longitude": ",".join(f"{b:.2f}" for _, b in cells),
         "elevation": ",".join(["nan"] * len(cells)), "start_date": START, "end_date": END, "daily": ",".join(VARS),
         "models": "era5", "timezone": "UTC"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "python-urllib"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:200]
            print(f"HTTP {e.code}: {msg}", flush=True)
            if e.code != 429 or "inute" not in msg or attempt == 3:      # only a per-minute limit is worth waiting for
                raise
            time.sleep(65)
    return data if isinstance(data, list) else [data]


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    pc = patch_cells()
    cells = sorted(set(zip(pc.cell_lat, pc.cell_lon)))
    print(f"{len(pc)} patches -> {len(cells)} ERA5 cells")
    frames = []
    for i in range(0, len(cells), BATCH):
        batch = cells[i:i + BATCH]
        path = CACHE / f"openmeteo_era5_temperature_{i // BATCH:03d}.json"
        if not path.exists():
            res = fetch(batch)
            assert len(res) == len(batch), f"asked for {len(batch)} cells, got {len(res)}"
            path.write_text(json.dumps({"cells": batch, "responses": res}))
            print(f"{path.name} saved", flush=True)
            time.sleep(PAUSE)
        saved = json.loads(path.read_text())
        assert [tuple(c) for c in saved["cells"]] == batch, f"{path.name} holds other cells; delete it and rerun"
        for (la, lo), r in zip(saved["cells"], saved["responses"]):
            d = r["daily"]
            frames.append(pd.DataFrame({"cell_lat": la, "cell_lon": lo, "date": pd.to_datetime(d["time"]),
                                        **{n: pd.array(d[v], dtype="Float64").to_numpy(float, na_value=float("nan")) for v, n in VARS.items()}}))
    t = pd.concat(frames, ignore_index=True)
    out = pc[["patch", "cell_lat", "cell_lon"]].merge(t, on=["cell_lat", "cell_lon"])
    out = out[["patch", "date", *VARS.values(), "cell_lat", "cell_lon"]].sort_values(["patch", "date"])
    out.to_parquet(OUT / "temperature.parquet", index=False)
    print(f"wrote outputs/temperature.parquet: {len(out):,} rows, {out.t_mean.isna().mean():.2%} missing, "
          f"mean {out.t_mean.mean():.1f} C, range {out.t_min.min():.1f} to {out.t_max.max():.1f} C")


if __name__ == "__main__":
    main()

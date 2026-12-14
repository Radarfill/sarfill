"""Cloud and shadow masks for every PASTIS-R Sentinel-2 image (Data Kit v2, decision D-18).

PASTIS-R ships no cloud mask, so we predict one per image with OmniCloudMask, which needs only
Red, Green and NIR (channels 2, 1, 6). Each image is masked on its own, so the mask at date t
never uses another date (past-only by construction).

Mask codes (uint8):
    0 clear, 1 thick cloud, 2 thin cloud, 3 cloud shadow, 255 invalid (D-07: a band < 0 or all bands 0)

    .venv/bin/python code/data_kit/cloud_masks.py --limit 20          # pilot: time it + QC figure
    .venv/bin/python code/data_kit/cloud_masks.py                     # all 2,433 patches (resumable)

Output: outputs/cloud_masks/CM_<patch>.npz  (array "mask", shape (T, 128, 128))
        outputs/figures/cloud_mask_qc.png  (with --qc)
"""

import argparse
import time
from pathlib import Path

import numpy as np

from pastis_starter import DATA, OUT, load_metadata

B2, B3, B4, B8 = 0, 1, 2, 6
CLEAR, THICK, THIN, SHADOW, INVALID = 0, 1, 2, 3, 255
MASK_DIR = OUT / "cloud_masks"


def invalid_pixels(s2):
    """D-07: any band negative, or all bands zero. s2: (T, 10, H, W)."""
    return (s2 < 0).any(axis=1) | (s2 == 0).all(axis=1)


def load_rgn(pid):
    """Red/Green/NIR stack for one patch, invalid pixels set to 0 (no-data) + the invalid mask."""
    s2 = np.load(DATA / "DATA_S2" / f"S2_{pid}.npy").astype(np.float32)
    bad = invalid_pixels(s2)
    rgn = s2[:, [B4, B3, B8]]
    rgn[np.repeat(bad[:, None], 3, axis=1)] = 0
    return rgn, bad


def mask_patches(pids, batch_size=32):
    """Masks for several patches in one model call (the models load once per call)."""
    from omnicloudmask import predict_from_batch

    loaded = [load_rgn(pid) for pid in pids]
    stack = np.concatenate([rgn for rgn, _ in loaded])
    pred = np.asarray(predict_from_batch(stack, batch_size=batch_size, inference_device="cpu", no_data_value=0))
    pred = pred.reshape(len(stack), *stack.shape[-2:]).astype(np.uint8)
    out, i = {}, 0
    for pid, (rgn, bad) in zip(pids, loaded):
        mask = pred[i:i + len(rgn)].copy()
        mask[bad] = INVALID
        out[pid] = mask
        i += len(rgn)
    return out


def qc_figure(pids, path, n=16, seed=0):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap

    rng = np.random.default_rng(seed)
    picks = []
    for pid in pids:
        m = np.load(MASK_DIR / f"CM_{pid}.npz")["mask"]
        cloudy = ((m == THICK) | (m == THIN) | (m == SHADOW)).mean(axis=(1, 2))
        # half partly-cloudy images (most informative), half random
        partly = np.where((cloudy > 0.1) & (cloudy < 0.9))[0]
        t = int(rng.choice(partly)) if len(partly) and rng.random() < 0.6 else int(rng.integers(len(m)))
        picks.append((pid, t))
    picks = picks[:n]
    cols = 4
    rows = int(np.ceil(len(picks) / cols))
    fig, axes = plt.subplots(rows, cols * 2, figsize=(cols * 4.2, rows * 2.2), dpi=100)
    cmap = ListedColormap(["#f2f2ee", "#2a78d6", "#86b6ef", "#e34948"])
    for k, (pid, t) in enumerate(picks):
        s2 = np.load(DATA / "DATA_S2" / f"S2_{pid}.npy", mmap_mode="r")[t].astype(np.float32)
        m = np.load(MASK_DIR / f"CM_{pid}.npz")["mask"][t]
        ax1, ax2 = axes.flat[2 * k], axes.flat[2 * k + 1]
        ax1.imshow(np.clip(s2[[B4, B3, B2]].transpose(1, 2, 0) / 3000, 0, 1))
        ax2.imshow(np.where(m == INVALID, 0, m), cmap=cmap, vmin=-0.5, vmax=3.5, interpolation="nearest")
        ax1.set_title(f"{pid} t={t}", fontsize=7)
        ax2.set_title("clear/thick/thin/shadow", fontsize=7)
        for a in (ax1, ax2):
            a.set_xticks([])
            a.set_yticks([])
    for a in axes.flat[2 * len(picks):]:
        a.axis("off")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, help="only the first N patches of a tile-spread sample")
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--group", type=int, default=30, help="patches per model call")
    ap.add_argument("--qc", action="store_true", help="draw a QC figure for the processed patches")
    args = ap.parse_args()

    MASK_DIR.mkdir(parents=True, exist_ok=True)
    meta = load_metadata()
    pids = sorted(meta)
    if args.limit:
        from pastis_starter import pick_patches
        pids = pick_patches(meta, args.limit, seed=1)

    todo = [pid for pid in pids if not (MASK_DIR / f"CM_{pid}.npz").exists()]
    done, t0, n_img = 0, time.time(), 0
    for k in range(0, len(todo), args.group):
        group = todo[k:k + args.group]
        for pid, mask in mask_patches(group, args.batch_size).items():
            out = MASK_DIR / f"CM_{pid}.npz"
            tmp = out.with_name(out.stem + ".tmp.npz")   # write-then-rename: a crash never leaves half a file
            np.savez_compressed(tmp, mask=mask)
            tmp.rename(out)
            done += 1
            n_img += len(mask)
        rate = n_img / (time.time() - t0)
        print(f"{done}/{len(todo)} patches, {n_img} images, {rate:.1f} img/s", flush=True)

    elapsed = time.time() - t0
    if n_img:
        print(f"done: {done} patches, {n_img} images in {elapsed:.0f} s ({n_img / elapsed:.1f} img/s)")
    if args.qc:
        qc_figure(pids, OUT / "figures" / "cloud_mask_qc.png")
        print("wrote outputs/figures/cloud_mask_qc.png")


if __name__ == "__main__":
    main()

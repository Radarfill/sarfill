# Branding

**The mark:** a leaf split along its middle vein.
- **The green half** is what an optical satellite (Sentinel-2) sees on a clear day.
- **The pink half** is filled in by radar waves (Sentinel-1) coming from the white radar source, which is what SARFill does when clouds hide a field.
- **The deep purple tile** is the night-and-cloud backdrop that radar works through.

| File | Use |
|---|---|
| `mark.svg`, `mark-512.png` | Avatar and icon (organization profile picture, `logo.png` on the org profile) |
| `mark-64.png` | Small icon / favicon |
| `banner.svg`, `banner.png` | Dark banner: README in dark mode, **social preview** (1280×640) |
| `banner-light.svg`, `banner-light.png` | Light banner: README in light mode |
| `make_brand.py` | Re-renders everything above from `mark.svg` |

## Colours

| Role | Dark background | Light background |
|---|---|---|
| Purple (tile, background) | `#4E2384` → `#1C0A33` (tile), `#2C1052` → `#12061F` (page) | `#FFFFFF` page, sub-line `#6B34A8` |
| Green (optical, "Fill") | `#22B45E` → `#86F0A6` leaf, text `#6FE39A` | text `#17914A` |
| Pink (radar, "SAR") | `#FF6FB5` | text `#C2257A` |
| White (midrib, radar source, tagline) | `#FFFFFF` | tagline `#2A1248` |

All banner text has a WCAG contrast of at least 4:1 against its background; the small sub-line is at least 7.8:1.
Wordmark font: Inter (800 for the name, 500 for the tagline, 600 for the sub-line).

## Re-render after editing `mark.svg`

`cairosvg` is not part of the main requirements:

```bash
uv pip install --python .venv/bin/python cairosvg
.venv/bin/python branding/make_brand.py
```

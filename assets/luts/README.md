# OpenMontage looks (3D LUTs)

Original, procedural `.cube` looks defined in `lib/looks.py`. The `.cube` files are
generated on demand (they are ~1 MB each, so they are not committed):

```bash
python scripts/generate_luts.py            # all looks, 33-point
python scripts/generate_luts.py --size 65  # higher precision for DaVinci/Premiere
```

`finishing_pass` (`look: "teal_orange"`) generates the file automatically on first use.
The same files work in DaVinci Resolve, Premiere Pro, Final Cut and CapCut desktop.

| Look | Best for |
|---|---|
| `teal_orange` | trailers, travel, action |
| `warm_film` | lifestyle, vlog, documentary |
| `clean_commercial` | product, ads, corporate |
| `moody_cinematic` | drama, storytelling |
| `bleach_bypass` | gritty, sport, urban |
| `golden_hour` | romance, weddings, sunsets |
| `mono_contrast` | editorial, fashion, emotional beats |

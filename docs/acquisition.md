# SC-002 | Reusable session inspection

**Status:** The session inspector was implemented and used during the verified 2025 Japanese Grand Prix qualifying retrieval. The subsequent [M02b research](research/m02b/README.md) used the cached session. This script checks feed availability and quality; it does not validate lap alignment.

## Run the inspector

From the repository root, with the project virtual environment activated:

```powershell
python scripts/inspect_session.py
```

Default identifiers: season **2025**, event **Japanese Grand Prix**, session **Q**, driver **VER** (fastest timed lap). To change them:

```powershell
python scripts/inspect_session.py --year 2025 --event "Japanese Grand Prix" --session Q --driver NOR
```

## Checks

- Stores API cache under the repository's ignored `data/cache/` folder.
- Uses FastF1's current `Cache.configure(cache_dir=...)` API.
- Reports exact session, driver, selected lap number, lap time and package version.
- Inspects `lap.get_car_data()` and `lap.get_pos_data()` **separately**.
- Reports samples, columns, absent expected channels, per-channel null counts, duplicate/missing/out-of-order timestamps, median positive interval and source flags.
- Does not merge or resample the feeds and does not write raw data to Git.

## Interpretation

Sample-count or timestamp differences across the car and position feeds are expected. Do **not** pair rows by index. `Date` is the timestamp used for this diagnostic. Position coordinates use the circuit provider's scale; their geometrical interpretation requires explicit verification.

This inspector checks availability and basic quality. It is **not** a lap comparison, track alignment, corner segmentation or validated Corner Influence Model.

See [methodology](methodology.md) and [data dictionary](data-dictionary.md).

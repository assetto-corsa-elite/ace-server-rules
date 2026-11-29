# Shared poster generation

The owner-approved **Portimao Temporary Results** poster is the design reference for every future stage. `tools/posters.py` is the actual producer-side generator; `config/posters.json` selects each role's composition. Use this engine for manual packages, feed production and TEST. Do not maintain a second list-based poster path in CM.

## Visual contract

Keep the navy canvas, cobalt/cyan/purple comparisons, light typography, official ACE mark and strong hierarchy. Amber denotes provisional status. Preserve actual car previews and actual circuit/layout imagery. A large photograph is context, not the data visualization. Every editorial composition must encode a sporting relationship through scale, position, connection or time. Detailed narration stays in the post.

Use a table principally for exact lap times and lap counts. Complete classifications and standings must retain every required entrant; the engine uses rank-flow connections and proportional points bars to carry those data visually. Paginate when necessary. Never remove lower-ranked drivers or fill spare space with repeated post paragraphs. The full-field lap report is a distinct, documented exception to the graphical highlight composition.

| Role | Composition | Required data under `data` |
| --- | --- | --- |
| `practice_highlights`, `qualifying_highlights` | Actual top-three cars, scaled best-lap gaps, recorded-lap bars | `drivers`: name, best_lap_ms, laps; top three require car_asset, car_model, skin_id |
| `practice_field`, `qualifying_report` | Complete exact lap/count report | `drivers`: name, best_lap_ms or null, laps, car_label |
| `forecast`, `next_round_forecast` | Actual entry cars, driver and team comparison charts | `drivers`, `teams`: name, value; first three drivers require exact skin fields; optional driver_title/team_title and driver_unit/team_unit |
| `pre_race_essentials` | Session timeline, scaled pit-window band, warning-counter flow | Three sessions (time_cet, label, minutes, optional extra_lap), race_minutes, pit_window_minutes [open, close], cut_warnings, restrictor_laps, wheels_out, settings |
| `pre_race_standings` | Complete driver/team points comparisons | `drivers`, `teams`: name, value |
| `qualifying_teams` | Connected teammate groups, paired gaps to pole | `teams`: name, members (name, best_lap_ms), at most two members per group |
| `race_podium` | Actual podium skins, winner in the centre, scaled finishing gaps, grid-to-finish links | `race`, `qualifying`; podium race rows require exact skin fields and gap_seconds |
| `race_classification` | Complete qualifying-to-race rank flow | `qualifying`, `race` with reconciled IDs |
| `race_consistency` | Consistency and lap-variation comparisons | drivers (name, consistency_percent, variation_seconds), method |
| `race_positions`, `race_gaps`, `race_gaps_top5` | Actual lap/time series with labelled axes | series (name, values [[x,y],…]), chart_title, x_label, y_label, method; lower_is_top for positions |
| `driver_standings`, `team_standings` | Complete proportional ranking | rows (name, value), chart_title, unit |
| `temporary_results` | Actual podium, scaled gaps, complete grid-to-finish flow, team finish marks | qualifying, race, teams (name, finishes); top-level status must be temporary |

Qualifying rows contain `id`, `name`, `best_lap_ms`; race rows contain `id`, `name`, `race_gap` (the actual displayed classification gap). Supply explicit reconciled classifications, never silently drop a DNS or missing qualifying identity. Where a source lacks a valid qualifying time, use a dedicated complete classification design rather than fabricate a lap to satisfy this layout. Each statistical input must be derived and verified before rendering. This engine lays out supplied data; it does not infer incidents, calculate final penalties or invent a forecast probability.

A selected highlights sample must be explicit in the title/method note and accompanied by the required complete report. `laps` means the stated source count, not automatically valid flying laps. Best-lap differences are not normalized race pace. Axis units and sample/method notes must distinguish official race gaps from reconstructed lap-time gaps. `null` y values break time-series lines; do not interpolate through missing observations. Split series beyond the distinct colour palette into clearly labelled panels retaining the complete field.

## Real assets and view rotation

A bundle's `assets` registry declares each image's id, path, kind, origin=`real`, HTTPS source_url, short credit and SHA-256. Optional download_url points to the original bytes. Track images additionally need track_id, view_id and source_image_id. Car previews additionally need car_model and skin_id, checked against each driver's supplied image identity. Retain source evidence tying the driver, model and skin to the relevant session or official entry. A practice car and an official entry car may differ; use the correct one for the panel. Never relabel another team's skin as the missing one.

Use clean source images, not an old poster as a photographic background. A registered `crop` is permitted only to extract an official logo. On-page photo fitting may crop an original image, but that does not make it a new view. Retain full credits and licence links in the bundle/sidecar and any distributed image package; the short on-poster credit is supplementary.

Each poster declares sequence_id, track_id and a `track_views` pool. `track-view-usage.json` records the chosen original image. Posters within the same sequence can share its chosen view; **different sequences must use different original views**, not recrops or renamed files. Original-image identity, identical bytes and view identity are checked. Keep the usage file and all its registry entries across a round's production. Do not reset it between sequence renders. Exhaustion blocks generation until a genuinely different real view is added. Start a separate scoped plan for the next round.

The historical Portimao example deliberately uses an overhead circuit photo for Practice, a different grandstand-sector photograph for Forecast and the server's actual track map for Briefing. Circuit landmarks/corner labels require separately verified coordinates; the engine does not guess them.

## Run

Python 3.10+ and Pillow are required for poster production. The text/feed validator remains independent of Pillow.

```bash
python "Championship Manager/tools/posters.py" \
  --bundle "Championship Manager/examples/portimao-poster-design/bundle.json" \
  --asset-root /absolute/path/real-assets \
  --output /absolute/path/rendered-posters \
  --download-assets
python -m unittest discover -s "Championship Manager/tests"
```

Provide --font-regular and --font-bold if the platform lacks Open Sans, DejaVu Sans or Arial. Layouts use 2200×3300 PNGs. Changed source bytes, invalid numbers, wrong asset identities, missing views, excessive density and overflowing labels fail generation. Correct the data/layout; do not bypass errors with invented placeholders or tiny text.

Every poster has top-level id, role, title, sequence_id, track_id, track_label, round_label, logo_asset, track_views, method_note and data. Do not supply copied body/paragraphs/bullets. A temporary poster must declare status=`temporary`; nested points fields are rejected. No final classifications/points may be inferred from temporary results.

The example is a historical reproduction, **not a scheduled publication**. It contains 19 practice identities and complete 23-driver/14-team pre-Portimao standings; the highlights and forecast explicitly select smaller comparison samples. It is outside catalog.json and cannot be automatically sent.

## Acceptance and integration

The generator writes PNGs and `.design.json` sidecars listing sources, visual encodings, method note, hash and `review_status: pending`. Automatic success does not mean visual acceptance. Inspect every final image at full size and phone width, recording the private acceptance required by EDITORIAL.md. Fix overlaps, misleading scale, inappropriate lists and missing data before attaching to a publication manifest. Never auto-mark the review passed.

After acceptance, copy the generated PNGs into the intended sequence assets, refresh hashes/byte sizes and revision/catalog using the existing feed protocol. Preserve the required number of posters, stable post IDs, names and existing publication gates. The consumer continues importing validated PNGs. This producer configuration does not add an unpinned runtime config to the feed snapshot contract.

ChatGPT/Codex uses these role profiles to produce the posts’ finished images. VSC must not implement poster generation in CM: CM imports and displays the producer-supplied PNGs. The repository tools belong to the editorial production workflow, not CM’s running delivery worker. Do not describe documentation changes as a deployed bot update. Already published archives remain historical until an explicit replacement package is prepared and validated.

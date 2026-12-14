---
read_when:
  - Considering orthophoto reconstruction for a Prague junction
  - Comparing procedural road markings against the Terra pilot
---

# Road marking reconstruction pilot

Keep the photographic reconstruction offline. The pilot reproduced useful details
at Jeseniova but sometimes lost markings at crop edges and proposed crossings where
the game has no matching pedestrian route. Use surveyed bays, explicit street tags
and the pedestrian network first. Use photographs to test procedural choices and
to investigate junctions where those sources leave gaps.

## Method

The [replay](../pipeline/experiments/marking_replay/) stores Terra's observations
for 20 junctions and a separate nine-image Jeseniova mosaic. Each 960 px square
covers 48 m. Centres in EPSG:5514 were reconstructed from sample selection and
rounded to metres. Only two had independent centre metadata for comparison.
The mosaic uses the CLI responses. The individual sites use API responses.

The fitter checks repeated zebra stripes in shadow-adjusted contrast, estimates
hatch spacing and matches bicycle and chevron silhouettes before placing lines.
It fits runs and chooses dash length, gap and phase from contrast along the axis.
It scores each crop independently before removing overlaps, preferring runs
further inside their crop. The export clips paint to game tiles. A crossing
without a nearby pedestrian axis in a compatible direction stays in the review
gallery and is omitted from exported paint. Existing game arrows remain separate.

## Findings

[Per-site scores](../pipeline/experiments/marking_replay/benchmark.csv) use
one-to-one matches of like orientation within 2 m. Nineteen sites had references.
The same sites informed tuning and scoring. The 47 approximate centres include a
split crossing counted as one. They do not measure stripe quality or lane accuracy.

| Stage | Matched centres |
| --- | ---: |
| Terra proposals | 45/47 |
| Fitted geometry including review | 41/47 |
| Export after pedestrian check | 34/47 |

Three losses were partial crossings at sites 12, 13 and 22. At U Branek a fitted
centre moved just over the tolerance. Seven further matches lacked a compatible
pedestrian axis. Check adjacent imagery and the actual walking routes before
using those crossings. Check forks and arrow conflicts at sites 2 and 3.

With the central CLI response held fixed, adding eight neighbours kept both
bicycle symbols and 93.4% of line area within 30 cm of the original in the
central 40 m square. Previously these figures were one bicycle and 91.8%.
Reversing input order gave identical masks. Comparing the independent API
response with the mosaic gave only 72.7% line agreement in the same direction.
The control measures repeatability, not correctness.

## Replay

Run from the checkout with the pipeline environment, a built praha_now map
and the original marking-photos.zip archive. The archive is separate from Git.
Newer imagery may fail the SHA-256 checks. A different game map may change
the results. The pilot used d6d7d53a with local development changes.

```sh
unzip -n marking-photos.zip -d pipeline/.cache/marking-replay
for step in export evaluate control stability test_replay; do
  pipeline/.venv/bin/python -B "pipeline/experiments/marking_replay/$step.py" || break
done
```

All outputs go to pipeline/.cache/marking-replay. The audit records rejected
proposals and review reasons. Results count zebras, hatches, line fragments
and pictograms in columns z, h, l and p. Site 117 is the independent mosaic.
No model key, tile rebuild or runtime changes are needed.

Cropped orthophotos and derived observations © [IPR Praha](https://gs-pub.praha.eu/imgs/rest/services/ort/mimovegetacni_letecke_snimkovani/ImageServer),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

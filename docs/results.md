# WMT26 preliminary organizer results

Team rupiah ranked **fifth of eight teams for English** and **third of four
for Indonesian** in the [organizers' preliminary release][release]. These scores
describe the submitted files. They do not measure a new run of the reconstruction.

The first table uses each video's `final_score` on the 0–100 scale, with
equal weight per video. The second reports **rupiah minus the other team**
on videos both teams submitted. Positive differences favor rupiah.

| Target | Videos | Mean | Population SD | Rank | Human-corrected | AI fallback |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| en | 100 | 70.89 | 13.59 | 5/8 | 80 | 20 |
| id | 100 | 67.60 | 18.18 | 3/4 | 100 | 0 |

| Target | Other team | Shared videos | Mean difference | Paired 95% interval |
| --- | --- | ---: | ---: | ---: |
| en | ReopenAI | 100 | -19.30 | [-22.09, -16.75] |
| en | LensLinguals | 100 | -4.36 | [-7.64, -1.17] |
| en | AuditTranslate | 100 | -3.81 | [-6.54, -1.10] |
| en | laniqo | 100 | -3.26 | [-6.49, -0.21] |
| en | BVSLP | 100 | +10.41 | [+6.46, +14.29] |
| en | paramanandaAI | 100 | +15.25 | [+9.77, +20.93] |
| en | SubVision | 100 | +21.12 | [+15.85, +26.55] |
| id | ReopenAI | 100 | -20.25 | [-24.35, -16.07] |
| id | laniqo | 100 | -6.67 | [-10.88, -2.50] |
| id | BVSLP | 100 | +5.18 | [+0.53, +9.70] |

For each pair, the script sorts the shared video IDs, computes one difference
per video, and resamples the differences with replacement 10,000 times. It
uses seed 0 and the 250th and 9,750th sorted means. An interval containing
zero is consistent with sampling noise. The intervals describe variation
across videos. They do not account for new model runs, judge variability,
or multiple comparisons.

## Reproduce both tables

Obtain `premilinary_evaluation_results_detailed.jsonl` from [revision
5bed31c][release]. The spelling follows the upstream filename. Keep the
file under `data/` on a trusted machine. It contains subtitle excerpts.

```bash
uv run --locked scripts/summarize_results.py \
  data/premilinary_evaluation_results_detailed.jsonl --check
```

`--check` verifies the input SHA-256 and compares both generated tables to
this page. Without it, the script summarizes another compatible local file.
The command prints aggregate results only.

## Limits on comparisons

The [submitted files](submission.md) combine two pipelines on different
videos. These tables cannot establish which pipeline translates better.
The archived baseline and advanced evaluation CSVs also cover different
subsets. For a controlled comparison, run both methods on identical videos,
use the same references and alignment rules, and pair scores by video.
The local [reference metrics](reproducibility.md#evaluate-local-translations)
use a different scale and source of supervision.

[release]: https://github.com/jasonNLP/wmt26_video_subtitle_translation/tree/5bed31cbce59ff3644d32cf4d79eb685deb953fb

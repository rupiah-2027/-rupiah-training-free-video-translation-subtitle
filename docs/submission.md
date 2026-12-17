# How the historical submission was reconstructed

Team rupiah submitted Chinese-to-English and Chinese-to-Indonesian subtitles.
All 200 submitted SRT files match the corresponding copies in the
[organizer release][release] by SHA-256. That connects the
[preliminary scores](results.md) to the historical files.

## How the hybrid preset selects a pipeline

The private manifest records which archived run outputs match each submitted
file byte for byte. A match under `out_icl` selects ICL. A match under
`out_p1` selects the advanced pipeline. The preset requires exactly one
of these two run families for every input and target. It does not use
reference texts or organizer scores.

| English route | Indonesian route | Videos |
| --- | --- | ---: |
| ICL | ICL | 80 |
| Advanced | Advanced | 19 |
| Advanced | ICL | 1 |

The cross-language difference is why the routing key includes both video
and target language. For each target, two ICL outputs also match `out_pe`
and one advanced output also matches `out_p1_pe`. The reconstruction uses
the matching base route in these cases. Identical files cannot establish
whether someone ran a post-editor that left the text unchanged.

Neither the manifest nor the file hashes explain why the original team
selected particular outputs. The hybrid preset replays recorded choices.
For new videos, select ICL or advanced explicitly. Comparing their scores on
the historical routing groups would confound translation method with video
selection.

## Verify the evidence

Follow the [local verification instructions](reproducibility.md#check-the-historical-submission).
To include the independent organizer copy, point `--organizer` at the team
directory containing `en/` and `id/`:

```bash
uv run --locked scripts/verify_submission.py \
  --src data/source --zip data/submission.zip \
  --provenance data/PROVENANCE.tsv --organizer data/organizer/submissions/rupiah
```

The verifier checks both sets of submitted files against the same manifest,
then checks the source cue count, indices and timestamps. It reports 940
timestamp boundaries where the old conversion truncated one millisecond.
The reconstruction preserves exact source milliseconds. Generating new
translations is a separate experiment.

Keep the ZIP, per-video manifest, source files and organizer copies local.
The [synthetic example](../examples/README.md) demonstrates routing without
the historical test split.

[release]: https://github.com/jasonNLP/wmt26_video_subtitle_translation/tree/5bed31cbce59ff3644d32cf4d79eb685deb953fb

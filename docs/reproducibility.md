# Reproduce and check a run

## What the archive establishes

See [the submission analysis](submission.md) for the per-language choices,
[environment records](environment.md) for package versions, and
[preliminary results](results.md) for the organizer scores.

The reconstruction uses the ICL runner from revision `79b2984` and the
advanced pipeline from `07099a5`, also present in `576ac13`. The private
submission manifest identifies matching outputs by SHA-256. Some files also
match a post-edit run. A hash match identifies identical text and timing,
but cannot establish which command produced the file.

The hybrid preset selects ICL for matches in `out_icl` and the advanced
pipeline for matches in `out_p1`. It rejects missing, duplicate, or ambiguous
routes. These choices are per video and language. There is no learned router
for new videos. Without the historical manifest, choose either pipeline.

The default model and port follow the saved server configuration and an
archived inference client. The original main branch specified a smaller
model. The exact launch commands, model revisions, ICL window, and random
state for each historical job remain unverified. This release fixes the
server and request seeds at zero. The client uses `top_p=0.6`, `top_k=20`,
a repetition penalty of `1.05`, and a maximum of 512 output tokens.

Output bytes can differ even with the same settings. The original writer
converted seconds through floating point and sometimes truncated one
millisecond. This version uses integer milliseconds. Sampling and model
runtime versions can also change translations.

## Check the historical submission

Keep the submission, Chinese subtitles, and manifest on a trusted machine.
The following commands use local paths relative to the repository root.
The manifest is a tab-separated file with `vid`, `lang`, `sources`, and
`sha256` columns. Translation only needs the first three. `sources` lists
run directories, such as `result/out_icl/`.

```bash
uv run --locked scripts/verify_submission.py \
  --src data/source --zip data/submission.zip \
  --provenance data/PROVENANCE.tsv
```

This verifies ZIP members against the manifest, checks cue indices and counts,
and reports timestamp differences explained by the original conversion.
It does not run a translation model or upload files.

Check the route counts before generating any translations:

```bash
uv run --locked scripts/translate.py @configs/hybrid.args \
  --in data/source --out runs/hybrid \
  --provenance data/PROVENANCE.tsv --dry-run
```

With the original manifest, both commands report these counts:

| Target | ICL | Advanced |
| --- | ---: | ---: |
| English | 80 | 20 |
| Indonesian | 81 | 19 |

After [starting vLLM and obtaining CometKiwi access](../README.md#compare-the-pipelines),
run the hybrid pipeline:

```bash
uv run --locked --extra neural scripts/translate.py @configs/hybrid.args \
  --in data/source --out runs/hybrid --provenance data/PROVENANCE.tsv
```

## Build a terminology database

The [synthetic example](../examples/README.md) exercises this step offline.
For your own terms, create UTF-8 TSVs in `data/terms/manual/`. Use `zh`
for the Chinese headword and `category` for the term type. Supply `en`,
`id`, or both for translations. Separate alternatives with semicolons.
Optional fields are `register`, `meaning_en`, `avoid`, and `license`.

```bash
uv run --locked scripts/build_termdb.py \
  --manual data/terms/manual --raw data/terms/raw \
  --attested data/source --out data/termdb.jsonl
```

The builder merges matching headwords, keeps categorized terms of at least
two characters, and requires a usable English or Indonesian rendering.
`--attested` restricts the result to terms matched in local Chinese cues.
Omit that flag for a reusable glossary. Use `--termdb data/termdb.jsonl`
with `scripts/translate.py` for optional edits or `scripts/evaluate.py`
for terminology recall.

For additional sources, place any of these files under `--raw`:

| Filename | Format |
| --- | --- |
| `cedict.txt` | CC-CEDICT English glosses. `--fetch` downloads this file if absent. |
| `cidict.txt` | CC-CIDICT Indonesian glosses in the same format |
| `idiomkb.json` | IdiomKB records with `idiom` or `zh` and `en_meaning` |
| `petci.tsv` | PETCI headword and English translations, without a header |

The default build reads local files only. `--enrich` sends incomplete entries
to the configured translation server. Filter the terms first to limit calls.
Check each source's license yourself. `--exclude-nc` drops combined entries
with a noncommercial label before enrichment. Unknown terms retain an
`unknown` license label. Neither filtering nor attribution grants permission
to redistribute a database.

## Evaluate local translations

Put reference files named `<video>_en.srt` and `<video>_id.srt` in
`data/references/`. Alternatively, place `data.csv` and the files it names
in that directory. The CSV must have `episode`, `EN Subtitle`, and
`ID Subtitle` columns. The evaluator matches `episode` to `video_title` in
the source metadata and reads the `[English]` or `[Indonesian]` filename
prefix to identify the language.

```bash
uv run --locked scripts/evaluate.py \
  --src data/source --hyp runs/icl --ref data/references \
  --langs en id --out runs/icl/scores.csv
```

The evaluator reports reference coverage and fails on missing hypotheses
for videos with references. To evaluate a subset, point `--src` at that
subset. Each source interval receives the text of every overlapping cue.
An interval with no overlap contributes an empty string. The CSV includes
empty counts, BLEU, chrF, chrF++, and the fraction of output cues with
readability violations. `__ALL__` is the corpus score for one language.

For COMET and CometKiwi, add `--extra neural` to `uv run` and `--neural`
to the script. The reference model is `Unbabel/wmt22-comet-da`. This
release omits the old `xcomet` column because the old scorer defaulted to
the same COMET checkpoint. `--termdb` adds terminology recall. These local
metrics are separate from the organizers' official evaluation.

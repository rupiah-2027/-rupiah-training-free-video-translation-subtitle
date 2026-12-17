# Try the ferry example

Run these commands from the repository root. They use invented dialogue and
hand-written translations, so you can check the file formats without a GPU.
All generated files stay in the ignored `runs/demo/` directory.

```bash
uv run --locked examples/make_demo.py
uv run --locked scripts/build_termdb.py \
  --manual runs/demo/manual --raw runs/demo/raw \
  --attested runs/demo/source --out runs/demo/terms.jsonl
uv run --locked scripts/translate.py @configs/hybrid.args \
  --in runs/demo/source --out runs/demo/translations \
  --provenance runs/demo/routes.tsv --dry-run
```

The builder writes one place name, `星港`. The dry run reports one English
ICL job and one Indonesian advanced job. It makes no inference requests.

| File under `runs/demo/` | Contents |
| --- | --- |
| `source/ferry_zh.srt` | Two Chinese cues about waiting for a boat |
| `source/ferry_metadata.json` | Episode title and synopsis |
| `expected/ferry_en.srt`, `expected/ferry_id.srt` | Illustrative translations with the same timestamps |
| `manual/places.tsv` | Bilingual glossary source |
| `routes.tsv` | Per-language routing decisions for this example |
| `terms.jsonl` | Runtime glossary created by the builder |

## Translate and evaluate with a server

After [starting the server](../README.md#translate-an-episode), try ICL with
selective terminology edits:

```bash
uv run --locked scripts/translate.py @configs/icl.args \
  --in runs/demo/source --out runs/demo/translations --termdb runs/demo/terms.jsonl
uv run --locked scripts/evaluate.py \
  --src runs/demo/source --hyp runs/demo/translations --ref runs/demo/expected
```

The translations may differ from the examples. Two cues are enough to check
alignment and file handling, but too few to assess translation quality.

# How the translation pipelines work

Each job translates one video into one language. The runner reads the Chinese
subtitles and optional metadata, then calls `translate_cues` with either
`ICL` or `Advanced`. Each call starts with empty history. Cues within an
episode run in order because the next prompt can depend on the previous
translation. `--workers` can run independent ICL jobs concurrently.

## Zero-shot and in-context learning

The first cue uses the metadata synopsis when available. With no metadata,
the model receives just the translation instruction and cue text. The
zero-shot preset uses this rule for every cue.

In-context learning (ICL) adds up to `--window` previous source and translation
pairs as demonstrations. The ICL preset uses four pairs. The model generates
one greedy translation per cue. No external examples or training are required.

## Advanced translation

1. Hy-MT2 extracts recurring names and expressions from the episode into a
   glossary. `--no-glossary` skips this request. The full episode prompt must
   fit the serving context. Increase `MAX_MODEL_LEN` for longer episodes
   if GPU memory allows.
2. Each prompt includes available metadata, up to six prior Chinese cues,
   recent translations, and the glossary. Indonesian prompts include a
   register instruction. To add examples, supply a local `--fewshot-pool`
   with one Chinese text and one translation per line, separated by a tab.
   Use a single target language per pool. The runner selects the `--shots`
   closest examples by `difflib.SequenceMatcher` similarity.
3. The generator samples at temperatures `0.6`, `0.7`, `0.8`, `0.9`, `1.0`,
   and `1.1`. The `--n` option takes the first *n* temperatures. Empty and
   duplicate candidates drop out. If none remain, the job fails before
   writing the file.
4. For non-Chinese targets, the selector filters candidates that contain Han
   characters when at least one alternative remains. If multiple candidates
   remain, `Unbabel/wmt22-cometkiwi-da` scores them against the Chinese cue.
   The highest score wins. Ties favor the earlier candidate.
5. `--postedit` requests one refinement of the selected text. A final pass
   replaces untranslated source terms with their glossary renderings. The
   resulting translation enters the history for the next cue.

## Optional terminology edits

`--termdb PATH` applies a separate pass after the episode is complete. It is
mutually exclusive with `--postedit`. Supply a local JSONL file with one
record per line, for example:

```json
{"zh":"星港","equivalents":{"en":["Star Harbor"],"id":["Pelabuhan Bintang"]}}
```

The matcher takes the longest non-overlapping headwords in each source cue.
Only matched cues reach the editor. The filter rejects empty edits, leaked
Han text in non-Chinese targets, fewer matching terms, or more readability
violations. This pass is off in all four presets.

## Subtitle timing

Every mode preserves the source sequence and timestamps. Readability checks
flag more than two lines, more than 42 characters per line, or more than 17
characters per second. These are diagnostic thresholds. The translator does
not split, merge, or retime the cues.

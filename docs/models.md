# Models and access

The reconstruction trains no weights. The generator supplies translations,
glossaries and optional edits. Only the advanced path can invoke the reranker.
The reference-based scorer runs during evaluation.

| Role | Checkpoint | Parameters | License and access |
| --- | --- | ---: | --- |
| Generator | [tencent/Hy-MT2-7B][hy] | 8,029,540,352 | [Apache 2.0][hy-license], public |
| Reference-free reranker and evaluation | [Unbabel/wmt22-cometkiwi-da][kiwi] | approximately 565M | [CC BY-NC-SA 4.0][kiwi-license], gated |
| Reference-based evaluation | [Unbabel/wmt22-comet-da][comet] | approximately 581M | [Apache 2.0][comet-license], public |

The links identify the revisions used to check the documentation. The
historical jobs did not record exact checkpoint revisions. The runtime
resolves model names through vLLM and COMET, so local caches and upstream
updates can change which weights load.

## Parameter counts

`Hy-MT2-7B` is the upstream name. The table uses the Hub's safetensors
parameter count. The two COMET estimates include the encoder without pooling
and the regression head. They use the [CometKiwi configuration][kiwi-config]
and [COMET configuration][comet-config] with the head dimensions in
`unbabel-comet` 2.2.7. The estimates omit small learned layer-mixing weights.
Confirm the exact counts from loaded checkpoints when running the models.

```bash
uv run --locked scripts/inspect_environment.py --models
```

This command requests only public Hub metadata and encoder configurations.
It sends no subtitles and downloads no weights. The advanced inference path
uses approximately 8.6 billion parameters when both models run. Generating
multiple candidates reuses the same generator. The reference-based COMET
model does not participate in translation.

## Access and reuse

Before using CometKiwi, accept its terms on the [model page][kiwi] and
authenticate on the machine that runs the scorer. Keep tokens out of the
repository. Use the `neural` extra for reranking and neural evaluation.
Zero-shot and ICL translation do not need a COMET checkpoint.

The repository's [Apache 2.0 license](../LICENSE) covers its code. The
checkpoints retain their own terms. In particular, CometKiwi has noncommercial
and share-alike conditions. Check those conditions and the
[WMT26 shared task rules][task] before redistributing weights or claiming
license compliance. This repository distributes no checkpoints.

[hy]: https://huggingface.co/tencent/Hy-MT2-7B/tree/125aa8a93ef1467be31637a92d434fe3fb78e15f
[hy-license]: https://huggingface.co/tencent/Hy-MT2-7B/blob/125aa8a93ef1467be31637a92d434fe3fb78e15f/LICENSE.txt
[kiwi]: https://huggingface.co/Unbabel/wmt22-cometkiwi-da/tree/1ad785194e391eebc6c53e2d0776cada8f83179a
[kiwi-license]: https://huggingface.co/Unbabel/wmt22-cometkiwi-da/blob/1ad785194e391eebc6c53e2d0776cada8f83179a/LICENSE
[kiwi-config]: https://huggingface.co/Unbabel/wmt22-cometkiwi-da/blob/1ad785194e391eebc6c53e2d0776cada8f83179a/hparams.yaml
[comet]: https://huggingface.co/Unbabel/wmt22-comet-da/tree/2760a223ac957f30acfb18c8aa649b01cf1d75f2
[comet-license]: https://huggingface.co/Unbabel/wmt22-comet-da/blob/2760a223ac957f30acfb18c8aa649b01cf1d75f2/LICENSE
[comet-config]: https://huggingface.co/Unbabel/wmt22-comet-da/blob/2760a223ac957f30acfb18c8aa649b01cf1d75f2/hparams.yaml
[task]: https://www2.statmt.org/wmt26/video-subtitle-translation.html

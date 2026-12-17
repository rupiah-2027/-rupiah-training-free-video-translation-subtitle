from types import SimpleNamespace

import pytest

from wmt26.inference import rerank
from wmt26.inference.pipeline import ICL, Advanced, translate_cues
from wmt26.subtitle_io import Cue


def fake_client(replies):
    prompts = []
    results = iter(replies)

    def create(**kwargs):
        prompts.append(kwargs["messages"][0]["content"])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=next(results)))]
        )

    return SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    ), prompts


def test_icl_uses_only_recent_pairs_and_preserves_timings():
    cues = [Cue(7, 1001, 2002, "甲"), Cue(9, 2002, 3003, "乙"), Cue(11, 3003, 4004, "丙")]
    client, prompts = fake_client(["A", "B", "C"])
    result = translate_cues(cues, "en", ICL(window=1), client=client, synopsis="Story")
    assert result == [Cue(7, 1001, 2002, "A"), Cue(9, 2002, 3003, "B"), Cue(11, 3003, 4004, "C")]
    assert all("Story" in p and "Prior source" not in p for p in prompts)
    assert "example translations" not in prompts[0]
    assert prompts[1].count("甲 -> A") == 1
    assert "甲" not in prompts[2] and "乙 -> B" in prompts[2]


def test_zero_shot_does_not_reuse_previous_cues():
    client, prompts = fake_client(["A", "B"])
    translate_cues([Cue(1, 0, 1000, "甲"), Cue(2, 1000, 2000, "乙")], "en", ICL(0), client=client)
    assert "甲" not in prompts[1] and "->" not in prompts[1]


def test_advanced_reranks_then_updates_recent_context(monkeypatch):
    calls = []

    def predict(data, **kwargs):
        calls.append(data)
        return SimpleNamespace(scores=[0.2, 0.8])

    monkeypatch.setattr(rerank, "_load_kiwi", lambda name: SimpleNamespace(predict=predict))
    client, prompts = fake_client(["甲 -> Ari", "wrong", "Halo", "甲", "Ya", "Ya", "Ya"])
    result = translate_cues(
        [Cue(1, 0, 1000, "甲"), Cue(2, 1000, 2000, "乙")],
        "id",
        Advanced(candidates=3),
        client=client,
    )
    assert [c.text for c in result] == ["Halo", "Ya"]
    assert calls == [[{"src": "甲", "mt": "wrong"}, {"src": "甲", "mt": "Halo"}]]
    assert "甲 -> Ari" in prompts[1] and "kamu/aku" in prompts[1]
    assert "Prior source lines" in prompts[4] and "甲 -> Halo" in prompts[4]


@pytest.mark.parametrize("strategy", [ICL(), Advanced(candidates=1, glossary=False)])
def test_empty_translation_is_an_error(strategy):
    client, _ = fake_client([" "])
    with pytest.raises(ValueError, match="cue 7"):
        translate_cues([Cue(7, 0, 1000, "甲")], "en", strategy, client=client)

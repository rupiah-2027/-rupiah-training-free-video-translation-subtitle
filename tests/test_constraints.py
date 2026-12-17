from wmt26.postprocessing.constraints import check_constraints, violation_rate
from wmt26.subtitle_io import Cue


def test_compliant_cue_passes():
    assert check_constraints("short line", duration_s=3.0) == []


def test_long_line_flagged():
    long_text = "x" * 60
    v = check_constraints(long_text, duration_s=10.0)
    assert any("line too long" in s for s in v)


def test_too_many_lines_flagged():
    v = check_constraints("a\nb\nc", duration_s=10.0)
    assert any("too many lines" in s for s in v)


def test_reading_speed_flagged():
    # 40 chars in 1s = 40 CPS, well over the 17 CPS cap
    v = check_constraints("x" * 40, duration_s=1.0)
    assert any("CPS" in s for s in v)


def test_violation_rate():
    cues = [Cue(1, 0, 3000, "ok"), Cue(2, 0, 1000, "x" * 50)]
    assert violation_rate(cues) == 0.5
    assert violation_rate([]) == 0.0

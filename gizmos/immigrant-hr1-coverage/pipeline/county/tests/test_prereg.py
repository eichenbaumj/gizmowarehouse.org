"""config.py must match the pre-registered thresholds in PREREG.md."""
import re

import config


def _prereg_block():
    text = (config.HERE / "PREREG.md").read_text()
    m = re.search(r"```prereg\n(.*?)```", text, re.S)
    assert m, "PREREG.md has no ```prereg block"
    out = {}
    for line in m.group(1).strip().splitlines():
        k, v = (s.strip() for s in line.split("=", 1))
        out[k] = v
    return out


def test_scalar_thresholds_match():
    block = _prereg_block()
    for k, v in block.items():
        if "," in v or not re.fullmatch(r"[0-9.]+", v):
            continue
        assert float(getattr(config, k)) == float(v), k


def test_list_settings_match():
    block = _prereg_block()
    assert [s.strip() for s in block["GATE_A_INCLUDED_COUNTS"].split(",")] == config.GATE_A_INCLUDED_COUNTS
    assert [s.strip() for s in block["GATE_A_EXCLUDED_STATES"].split(",")] == config.GATE_A_EXCLUDED_STATES
    assert [s.strip() for s in block["GATE_D_ANCHORS"].split(",")] == [f for f, _ in config.GATE_D_ANCHORS]
    assert [s.strip() for s in block["BAND_SPECS"].split(",")] == config.BAND_SPECS
    assert tuple(int(s) for s in block["GATE_B_FY"].split(",")) == config.GATE_B_FY
    assert tuple(int(s) for s in block["GATE_B_ENTRY_WINDOW"].split(",")) == config.GATE_B_ENTRY_WINDOW


def test_every_config_threshold_is_preregistered():
    block = _prereg_block()
    names = [n for n in dir(config) if n.startswith(("GATE_", "DECISION_", "SUPPRESS_"))]
    for n in names:
        if n in ("GATE_SPECS",):
            continue
        assert n in block, f"{n} is in config.py but not pre-registered"

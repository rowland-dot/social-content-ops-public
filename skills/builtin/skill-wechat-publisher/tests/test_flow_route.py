"""Issue 317: the publisher's image core knows the third subscription engine, IMG_PROVIDER=flow (Google Flow).

Runs the real core module under node (types stripped); skipped when node is not on PATH.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

CORE = Path(__file__).resolve().parents[1] / "scripts" / "baoyu_image_gen_core.ts"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not on PATH")


def run_core(tmp_path, body: str, provider: str):
    script = tmp_path / "check.mjs"
    script.write_text(f'import * as core from "{CORE.as_uri()}";\n{body}\n', encoding="utf-8")
    env = {**os.environ, "IMG_PROVIDER": provider}
    return subprocess.run([NODE, str(script)], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)


def test_the_setting_flow_chooses_the_flow_engine_and_its_default_model(tmp_path):
    r = run_core(tmp_path, 'const p = core.detectProvider({provider: null}); console.log(p, core.getDefaultModel(p));',
                 "flow")
    assert r.stdout.strip() == "flow flow-subscription", r.stdout + r.stderr


def test_the_flag_flow_chooses_the_flow_engine_even_when_the_setting_says_codex(tmp_path):
    r = run_core(tmp_path, 'console.log(core.detectProvider({provider: "flow"}));', "codex")
    assert r.stdout.strip() == "flow", r.stdout + r.stderr


def test_with_no_valid_setting_the_stop_message_names_all_three_values_and_no_key(tmp_path):
    r = run_core(tmp_path, 'try { console.log(core.detectProvider({provider: null})); } '
                           'catch (e) { console.log("ERR:" + e.message); }', "")
    assert "ERR:" in r.stdout, r.stdout + r.stderr
    for setting in ("IMG_PROVIDER=codex", "IMG_PROVIDER=google", "IMG_PROVIDER=flow"):
        assert setting in r.stdout, r.stdout
    assert "API_KEY" not in r.stdout

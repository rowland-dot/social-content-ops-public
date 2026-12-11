"""Issue 29: the scene of main image 1 names the props that act out the claim, and still carries no text and no pack. Stand-in data only."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "builtin" / "tmall-product-content" / "scripts"
SHARED = ROOT / "skills" / "shared" / "scripts"
sys.path.insert(0, str(SCRIPTS)); sys.path.insert(0, str(SHARED))

import pytest
import tmall_scene as scene

def test_the_scene_prompt_names_the_props_and_asks_for_no_text_and_no_pack():
    props = ["一勺粉末落进咖啡杯", "新鲜的牧场青草"]
    p = scene.scene_prompt("清晨的厨房台面", props)
    assert "清晨的厨房台面" in p and all(x in p for x in props)
    assert "没有任何文字" in p and "没有任何产品包装" in p and "留出" in p            # no words, no pack, and room left where the real pack is laid

def test_a_scene_prompt_with_no_props_is_refused_because_the_scene_must_act_out_the_claim():
    for empty in ([], [""], ["  "]):
        with pytest.raises(ValueError, match="props"):
            scene.scene_prompt("清晨的厨房台面", empty)

"""Tests for PyS v1.0 i18n: full block-label coverage in all 32 languages."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pys.core import i18n  # noqa: E402

BLOCK_KEYS = [
    "when_flag", "when_key", "move", "turn_right", "turn_left", "goto_xy",
    "glide_xy", "change_x", "change_y", "set_direction", "say", "say_for",
    "show", "hide", "change_size", "set_size", "next_costume", "play_sound",
    "set_volume", "stop_sounds", "wait", "repeat", "forever", "if", "if_else",
    "stop_all", "set_var", "change_var", "show_var", "set_random", "op_add",
    "print_text", "touching_edge", "touching_sprite", "ask", "reset_timer",
    "list_add", "list_remove", "list_clear", "list_length",
    "define_function", "call_function",
]

# Sample values for every placeholder used by any block label.
SAMPLE_PARAMS = {
    "key": "space", "steps": 10, "degrees": 90, "x": 0, "y": 0, "secs": 2,
    "dx": 10, "dy": 10, "text": "سلام!", "amount": 10, "size": 100,
    "sound": "Meow", "volume": 80, "times": 4, "condition": "x > 0",
    "var": "score", "value": 5, "min": 1, "max": 10, "a": 1, "b": 2,
    "other": "Cat", "index": 1, "list": "items", "name": "jump",
}

UNRESOLVED = re.compile(r"\{[^}]*\}")


def test_block_labels_all_languages():
    langs = [code for code, _name in i18n.LANGUAGES]
    assert len(langs) == 32, langs
    assert len(BLOCK_KEYS) == 42, len(BLOCK_KEYS)
    checked = 0
    for lang in langs:
        # the label must exist in this language's own dict (not a fallback
        # to the raw key); note en "show"/"hide"/"forever" legitimately
        # equal their keys, so check the dict, not the rendered text.
        own = i18n._STRINGS.get(lang) or i18n._PARTIAL.get(lang) or {}
        for key in BLOCK_KEYS:
            assert key in own, (lang, key, "missing from own dict")
            label = i18n.block_label(lang, key, SAMPLE_PARAMS)
            assert isinstance(label, str) and label.strip(), (lang, key)
            assert not UNRESOLVED.search(label), (lang, key, label)
            checked += 1
    print(f"OK i18n v1: {checked} block labels "
          f"({len(langs)} langs x {len(BLOCK_KEYS)} keys) all render, "
          "no unresolved placeholders")


def test_new_category_keys():
    for lang, _name in i18n.LANGUAGES:
        for key in ("cat_sensing", "cat_lists", "cat_functions"):
            val = i18n.get_string(lang, key)
            assert val and val != key, (lang, key)
    print("OK i18n v1: cat_sensing/cat_lists/cat_functions present in all 32 langs")


def test_fa_en_spot_checks():
    assert "قدم" in i18n.block_label("fa", "move", {"steps": 10})
    assert i18n.block_label("en", "move", {"steps": 10}) == "move 10 steps"
    assert i18n.block_label("fa", "say", {"text": "سلام"}) == "بگو سلام"
    assert i18n.block_label("en", "say", {"text": "hi"}) == "say hi"
    assert i18n.block_label("fa", "list_add", {"value": 1, "list": "آیتم‌ها"}) \
        == "اضافه کن 1 به آیتم‌ها"
    assert i18n.block_label("en", "list_length", {"var": "n", "list": "items"}) \
        == "set n to length of items"
    assert i18n.get_string("fa", "cat_sensing") == "حسگرها"
    assert i18n.get_string("en", "cat_functions") == "Functions"
    print("OK i18n v1: fa/en spot-checks pass")


if __name__ == "__main__":
    test_block_labels_all_languages()
    test_new_category_keys()
    test_fa_en_spot_checks()
    print("ALL V1 I18N TESTS PASSED")

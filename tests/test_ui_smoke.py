"""Smoke tests for the PyS Flet UI (no window needed).

Verifies: the block interpreter moves the sprite correctly, palette and
workspace controls construct headlessly, and generated code stays in sync.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402

import main as app  # noqa: E402
from pys.core import blocks as blocks_mod  # noqa: E402
from tests.test_codegen import sample_blocks  # noqa: E402


def test_interpreter():
    async def run():
        sprite = app.RuntimeSprite({"x": 0, "y": 0, "direction": 90})
        steps = []

        async def emit():
            steps.append(1)

        await app.execute_blocks(sample_blocks(), sprite, emit=emit)
        # move 10 right, then a 4-sided square back to (10, 0)
        assert abs(sprite.x - 10) < 1 and abs(sprite.y) < 1, (sprite.x, sprite.y)
        assert sprite.direction == 90, sprite.direction
        assert sprite.say_text == "سلام!", sprite.say_text
        assert sprite.vars.get("امتیاز") == 1, sprite.vars
        assert steps, "emit was never called"
        # if / set_random / glide
        sprite2 = app.RuntimeSprite()
        await app.execute_blocks([
            {"def": "if", "params": {"condition": "x == 0"}, "children": [
                {"def": "move", "params": {"steps": 5}, "children": []}]},
            {"def": "set_random", "params": {"var": "عدد", "min": 1,
                                             "max": 1}, "children": []},
            {"def": "glide_xy", "params": {"secs": 0.1, "x": 20, "y": 10},
             "children": []},
        ], sprite2)
        assert sprite2.x == 20 and sprite2.y == 10, (sprite2.x, sprite2.y)
        assert sprite2.vars["عدد"] == 1
        print("OK interpreter: move/repeat/if/random/glide, vars, say")
    asyncio.run(run())


def test_controls_construct():
    state = app.AppState()
    palette = app.build_palette(state)
    # v1.0: each palette button is wrapped in an ft.Draggable
    # (drag it onto the workspace to add the block); count both forms.
    n_buttons = sum(
        1 for sec in palette.controls
        if isinstance(sec, ft.FilledButton)
        or (isinstance(sec, ft.Draggable)
            and isinstance(sec.content, ft.FilledButton)))
    assert n_buttons == len(blocks_mod.BLOCKS), n_buttons
    stage = app.build_stage(state)
    assert isinstance(stage, ft.Container)
    assert state.sprite_dot is not None and state.say_bubble is not None
    code = state.generated_code()
    assert "def main():" in code
    print(f"OK ui-construct: palette has {n_buttons} block buttons, "
          "stage + live code pane build headless")


def test_workspace_rows():
    state = app.AppState()
    state.project["blocks"] = sample_blocks()
    rows = app.build_workspace_rows(state, state.project["blocks"], [], None)
    assert len(rows) >= 6, len(rows)  # 6 top blocks + 1 nested container
    print(f"OK workspace: {len(rows)} rows for sample project")


if __name__ == "__main__":
    test_interpreter()
    test_controls_construct()
    test_workspace_rows()
    print("ALL UI SMOKE TESTS PASSED")

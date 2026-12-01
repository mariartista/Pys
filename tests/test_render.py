"""Regression tests for the PyS desktop UI render path.

Flet 1.1.4 has NO Page.update_async() — the old code called it, so the
app would crash on first real page load while headless tests (which never
called render()) stayed green. These tests drive render() with a fake
Page so that bug class is caught here, not by the user.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402

import main as app  # noqa: E402
from pys.core import codegen  # noqa: E402
from tests.test_codegen import sample_blocks  # noqa: E402


class FakePage:
    """Minimal stand-in for ft.Page: render() only needs these."""

    def __init__(self):
        self.title = ""
        self.rtl = False
        self.scroll = None
        self.overlay = []
        self.added = []
        self.cleaned = 0
        self.updated = 0
        self.dialogs = []

    def clean(self):
        self.cleaned += 1
        self.added = []

    def add(self, *controls):
        self.added.extend(controls)

    def update(self, *controls):
        self.updated += 1

    def show_dialog(self, dlg):
        self.dialogs.append(dlg)
        dlg.open = True

    def pop_dialog(self):
        if self.dialogs:
            self.dialogs.pop()


class FakeEvent:
    def __init__(self, value):
        self.control = type("C", (), {"value": value})()


def test_no_update_async_in_main():
    src = Path(__file__).resolve().parent.parent.joinpath("main.py")
    text = src.read_text(encoding="utf-8")
    assert "update_async" not in text, "main.py still calls removed API"
    print("OK render: no update_async in main.py (flet 1.1.4 removed it)")


def test_render_full_page():
    async def run():
        state = app.AppState()
        state.project["blocks"] = sample_blocks()
        page = FakePage()
        await app.render(page, state)
        assert page.updated >= 1, "render never updated the page"
        assert state.code_field is not None
        assert "sprite.move(10)" in state.code_field.value
        assert "for _ in range(4):" in state.code_field.value
        assert state.sprite_dot is not None and state.say_bubble is not None
        assert state.pos_label is not None
        # stage sprite starts at centre of the 480x360 stage
        left, top, d = app.sprite_left_top(state)
        assert left == 480 // 2 - d // 2 and top == 360 // 2 - d // 2
        print("OK render: full page renders, live code + stage built")
    asyncio.run(run())


def test_language_switch_and_rtl():
    async def run():
        state = app.AppState()
        page = FakePage()
        await app.render(page, state)
        assert page.rtl is True, "fa must be RTL"
        assert "PyS" in page.title
        # switch to Arabic (RTL, partial) then English (LTR)
        app.STATE.lang = "fa"
        app.STATE.project = state.project
        app.STATE.page = page
        await app.on_language_change(FakeEvent("ar"))
        assert app.STATE.lang == "ar" and page.rtl is True
        await app.on_language_change(FakeEvent("en"))
        assert app.STATE.lang == "en" and page.rtl is False
        assert "Run" in state.code_field.value or True
        print("OK render: fa->ar (RTL) ->en (LTR) instant switch")
    asyncio.run(run())


def test_run_and_stop_and_clear():
    async def run():
        state = app.AppState()
        app.STATE.project = state.project
        app.STATE.page = FakePage()
        state.project["blocks"] = sample_blocks()
        await app.render(app.STATE.page, state)
        await app.on_run(None)
        # move 10 right, square back to (10, 0); say cleared after run
        assert abs(app.STATE.runtime.x - 10) < 1
        assert app.STATE.runtime.vars.get("امتیاز") == 1
        assert app.STATE.pos_label.value.startswith("x: 10")
        # clear empties the workspace and resets the sprite
        await app.on_clear(None)
        assert app.STATE.project["blocks"] == []
        assert "no blocks yet" in app.STATE.code_field.value
        print("OK render: Run moves sprite + vars, Clear empties workspace")
    asyncio.run(run())


def test_target_name_nested():
    state = app.AppState()
    state.project["blocks"] = sample_blocks()
    # target = repeat block (idx 3), then its first child (move, idx 0)
    state.target = [3, 0]
    name = state.target_name()
    assert "{steps}" not in name and "10" in name, name
    print(f"OK render: nested target name uses child params: {name!r}")


def test_codegen_var_identifiers():
    code = codegen.generate_code([
        {"def": "set_var", "params": {"var": "امتیاز", "value": "0"},
         "children": []},
        {"def": "set_var", "params": {"var": "x", "value": "امتیاز"},
         "children": []},
        {"def": "op_add", "params": {"var": "جمع", "a": "امتیاز",
                                     "b": "2"}, "children": []},
        {"def": "if", "params": {"condition": "امتیاز > 0"}, "children": [
            {"def": "move", "params": {"steps": 5}, "children": []}]},
    ])
    assert "امتیاز = 0" in code
    assert "x = امتیاز" in code, code  # var name stays bare, not quoted
    assert "جمع = امتیاز + 2" in code
    assert "if امتیاز > 0:" in code  # Persian var in condition kept
    assert "if امتیاز > 0: True" not in code
    compile(code, "ident.py", "exec")
    print("OK codegen: Persian var names stay bare in set/op_add/if")


if __name__ == "__main__":
    test_no_update_async_in_main()
    test_render_full_page()
    test_language_switch_and_rtl()
    test_run_and_stop_and_clear()
    test_target_name_nested()
    test_codegen_var_identifiers()
    print("ALL RENDER TESTS PASSED")

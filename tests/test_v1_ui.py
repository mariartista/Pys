"""Tests for the PyS v1.0 UI features (multiple sprites/scenes/costumes,
real sounds, drag-and-drop helpers, FilePicker fallback, Windows export).

Runs headless with the FakePage from test_render — no window, no real
file dialogs, no audio device needed.
"""
import asyncio
import io
import json
import os
import subprocess
import sys
import tempfile
import wave
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402

import main as app  # noqa: E402
from pys.core import blocks as blocks_mod  # noqa: E402
from pys.core import codegen, project  # noqa: E402
from tests.test_codegen import sample_blocks  # noqa: E402
from tests.test_render import FakePage  # noqa: E402


def _fresh_state():
    """A clean AppState wired to the global STATE (handlers use it)."""
    state = app.AppState()
    app.STATE.project = state.project
    app.STATE.page = FakePage()
    app.STATE.runtimes = []
    app.STATE.sync_runtimes()
    return app.STATE


# ------------------------------------------------------- Task 1: migration
def test_old_format_migration():
    legacy = {
        "app": "PyS", "version": "0.1.0", "language": "fa",
        "sprite": {"name": "Cat", "x": 5, "y": -3, "direction": 45,
                   "size": 120},
        "blocks": sample_blocks(),
    }
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "legacy.pys"
        path.write_text(json.dumps(legacy, ensure_ascii=False),
                        encoding="utf-8")
        loaded = project.load_project(str(path))
    assert loaded["blocks"] == sample_blocks()
    assert len(loaded["sprites"]) == 1
    sprite = loaded["sprites"][0]
    assert sprite["name"] == "Cat" and sprite["x"] == 5
    assert sprite["y"] == -3 and sprite["direction"] == 45
    assert sprite["size"] == 120
    assert len(sprite["costumes"]) == 2
    assert sprite["costumes"][0]["emoji"] == "🐱"
    assert loaded["active_sprite"] == 0
    assert loaded["sprite"] is sprite  # legacy key == active sprite
    assert len(loaded["scenes"]) == 1
    assert loaded["scenes"][0]["color"] == "#FFFFFF"
    assert loaded["active_scene"] == 0
    # round-trip keeps the migrated shape
    with tempfile.TemporaryDirectory() as tmp:
        project.save_project(loaded, "migrated", base=tmp)
        again = project.load_project("migrated.pys", base=tmp)
    assert again["sprites"][0]["x"] == 5
    assert again["sprite"]["x"] == 5
    print("OK v1-ui: legacy v0.1 project migrates to sprites/scenes")


def test_default_project_v1():
    proj = project.default_project("fa")
    assert len(proj["sprites"]) == 1
    assert proj["sprites"][0]["name"] == "Cat"
    assert proj["sprites"][0]["costumes"] == [
        {"name": "costume1", "emoji": "🐱", "color": "#FFA500"},
        {"name": "costume2", "emoji": "😺", "color": "#4C97FF"},
    ]
    assert proj["scenes"] == [{"name": "Scene 1", "color": "#FFFFFF"}]
    assert proj["active_sprite"] == 0 and proj["active_scene"] == 0
    print("OK v1-ui: default_project is the v1.0 shape")


# --------------------------------------------- Task 1: sprite add/select/dup
def test_sprite_add_select_duplicate_delete():
    state = _fresh_state()
    assert len(state.runtimes) == 1 and state.runtime is state.runtimes[0]
    idx = app.add_sprite(state)
    assert idx == 1 and len(state.project["sprites"]) == 2
    assert len(state.runtimes) == 2
    assert state.project["active_sprite"] == 1
    assert state.runtime is state.runtimes[1]
    # positions are per-sprite: moving the new one leaves Cat alone
    state.runtimes[1].x = 50
    app.select_sprite(state, 0)
    assert state.runtime is state.runtimes[0] and state.runtime.x == 0
    app.select_sprite(state, 1)
    assert state.runtime.x == 50
    # duplicate keeps the copy's state but a new name
    dup = app.duplicate_sprite(state, 1)
    assert dup == 2 and len(state.project["sprites"]) == 3
    assert state.project["sprites"][2]["name"].endswith("copy")
    assert state.runtimes[2].x == 50
    # delete down to one sprite; the last one is protected
    assert app.delete_sprite(state, 2) is True
    assert app.delete_sprite(state, 1) is True
    assert len(state.project["sprites"]) == 1
    assert app.delete_sprite(state, 0) is False
    assert len(state.project["sprites"]) == 1
    assert state.runtime is state.runtimes[0]
    print("OK v1-ui: add/select/duplicate/delete sprite (min 1 kept)")


def test_stage_renders_all_sprites():
    async def run():
        state = _fresh_state()
        app.add_sprite(state)
        state.runtimes[1].x = 100
        state.runtimes[1].y = 50
        page = FakePage()
        await app.render(page, state)
        assert len(state.sprite_dots) == 2, len(state.sprite_dots)
        assert state.sprite_dot is state.sprite_dots[1]  # active = new one
        left, top, _d = app.sprite_left_top_for(state.runtimes[1])
        assert state.sprite_dots[1].left == left
        assert state.sprite_dots[1].top == top
        # the inactive sprite dot is rendered too, at Cat's position
        left0, top0, _ = app.sprite_left_top_for(state.runtimes[0])
        assert state.sprite_dots[0].left == left0
        assert state.sprite_dots[0].top == top0
        print("OK v1-ui: stage renders all sprites at their own x/y")
    asyncio.run(run())


def test_scene_switch_changes_stage_background():
    async def run():
        state = _fresh_state()
        page = FakePage()
        await app.render(page, state)
        assert state.stage_box.bgcolor == "#FFFFFF"
        app.add_scene(state, "Sky", "#BFE3FF")
        await app.render(page, state)
        assert state.project["active_scene"] == 1
        assert state.stage_box.bgcolor == "#BFE3FF"
        code = state.generated_code()
        assert "SCENE = (191, 227, 255)" in code, code
        assert "screen.fill(SCENE)" in code
        print("OK v1-ui: scene switch changes stage bg + generated SCENE")
    asyncio.run(run())


def test_costume_cycling():
    async def run():
        state = _fresh_state()
        # active sprite gets a third costume via the preset picker
        app.add_costume_from_preset(state, "🐶", "#C68A4B")
        assert len(state.active_sprite_dict()["costumes"]) == 3
        assert state.runtime.costume == 2
        # next_costume cycles 2 -> 0 -> 1 -> 2 (not hardcoded % 2)
        sprite = state.runtime
        await app.execute_blocks(
            [{"def": "next_costume", "params": {}, "children": []}], sprite)
        assert sprite.costume == 0, sprite.costume
        await app.execute_blocks(
            [{"def": "next_costume", "params": {}, "children": []}], sprite)
        assert sprite.costume == 1
        await app.execute_blocks(
            [{"def": "next_costume", "params": {}, "children": []}], sprite)
        assert sprite.costume == 2
        # picking an existing costume selects it instead of duplicating
        app.add_costume_from_preset(state, "🐶", "#C68A4B")
        assert len(state.active_sprite_dict()["costumes"]) == 3
        print("OK v1-ui: costume cycling uses the sprite's own list")
    asyncio.run(run())


def test_codegen_multi_sprite():
    proj = project.default_project("fa")
    proj["blocks"] = sample_blocks()
    state = _fresh_state()
    state.project["blocks"] = sample_blocks()
    app.add_sprite(state)
    app.select_sprite(state, 0)  # active = Cat, so it stays `sprite`
    code = state.generated_code()
    assert "sprite = Sprite(" in code
    assert "sprite_2 = Sprite(" in code
    assert "ALL_SPRITES = [sprite, sprite_2]" in code
    assert code.count("costumes=[") == 2, "each sprite carries costumes"
    assert "draw_stage(ALL_SPRITES)" in code
    compile(code, "multi.py", "exec")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "multi.py"
        path.write_text(code, encoding="utf-8")
        env = dict(os.environ, SDL_VIDEODRIVER="dummy",
                   PYS_DEMO_SECONDS="1", PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(path)], capture_output=True, text=True,
            encoding="utf-8", env=env, timeout=60)
        assert proc.returncode == 0, proc.stderr[-2000:]
        assert "move 10" in proc.stdout
    print("OK v1-ui: codegen emits both sprites + costumes, runs headless")


# ------------------------------------------------------- Task 2: sounds
def test_sound_wav_generation():
    player = app.SoundPlayer()
    paths = {}
    for name in ("Meow", "Pop", "Laser", "Clap", "Boing"):
        path = player.wav_path(name)
        paths[name] = path
        with wave.open(path, "rb") as wav:
            assert wav.getnchannels() == 1
            assert wav.getsampwidth() == 2
            assert wav.getframerate() == 22050
            assert wav.getnframes() > 1000, name
    durations = {n: wave.open(p, "rb").getnframes() / 22050
                 for n, p in paths.items()}
    # distinct durations: Pop is a short blip, Meow is longer
    assert durations["Pop"] < durations["Meow"], durations
    assert durations["Laser"] > durations["Pop"], durations
    # same name twice -> same cached file
    assert player.wav_path("Meow") == paths["Meow"]
    print(f"OK v1-ui: tone WAVs generated {durations}")


def test_sound_callback_wiring():
    async def run():
        events = []

        async def on_sound(kind, value):
            events.append((kind, value))

        sprite = app.RuntimeSprite()
        await app.execute_blocks([
            {"def": "play_sound", "params": {"sound": "Laser"},
             "children": []},
            {"def": "set_volume", "params": {"volume": 42}, "children": []},
            {"def": "stop_sounds", "params": {}, "children": []},
            {"def": "repeat", "params": {"times": 2}, "children": [
                {"def": "play_sound", "params": {"sound": "Pop"},
                 "children": []}]},
        ], sprite, on_sound=on_sound)
        assert events == [("play", "Laser"), ("volume", 42.0),
                          ("stop", None), ("play", "Pop"),
                          ("play", "Pop")], events
        assert sprite.volume == 42.0
        print("OK v1-ui: on_sound fires play/volume/stop, incl. in repeat")
    asyncio.run(run())


def test_sound_player_no_crash_without_audio():
    # pygame mixer may fail headless — play() must return a bool, never raise
    player = app.SoundPlayer()
    result = player.play("Meow")
    assert isinstance(result, bool)
    player.set_volume(50)
    assert player.volume == 0.5
    player.stop()  # must not raise
    print(f"OK v1-ui: SoundPlayer.play returns {result} headless, no crash")


# ------------------------------------------------------- Task 3: drag helpers
def _sample_tree():
    return [
        {"def": "move", "params": {"steps": 10}, "children": []},
        {"def": "say", "params": {"text": "hi"}, "children": []},
        {"def": "repeat", "params": {"times": 2}, "children": [
            {"def": "move", "params": {"steps": 5}, "children": []},
            {"def": "turn_right", "params": {"degrees": 90},
             "children": []},
        ]},
    ]


def test_drag_helpers_move():
    blocks = _sample_tree()
    # move root [0] to before root [2]
    app.move_block_to(blocks, [0], [2])
    assert [b["def"] for b in blocks] == ["say", "move", "repeat"], blocks
    # move inside a container: child [1] to before child [0]
    app.move_block_to(blocks, [2, 1], [2, 0])
    kids = blocks[2]["children"]
    assert [b["def"] for b in kids] == ["turn_right", "move"], kids
    # move a child out to the root end
    app.move_block_to(blocks, [2, 0], [3])
    assert [b["def"] for b in blocks] == ["say", "move", "repeat",
                                          "turn_right"]
    assert len(blocks[2]["children"]) == 1
    # moving a block inside itself is refused
    try:
        app.move_block_to(blocks, [2], [2, 0])
    except ValueError:
        pass
    else:
        raise AssertionError("self-move must raise ValueError")
    print("OK v1-ui: move_block_to (root, nested, cross-level, self-guard)")


def test_drag_helpers_insert():
    blocks = _sample_tree()
    app.insert_block_at(blocks, "wait", [1])
    assert blocks[1]["def"] == "wait" and len(blocks) == 4
    app.insert_block_at(blocks, "say", [2, 0])
    assert blocks[2]["children"][0]["def"] == "say"
    app.insert_block_at(blocks, "move", [])  # empty path appends at root
    assert blocks[-1]["def"] == "move" and len(blocks) == 5
    # out-of-range index clamps to the end instead of crashing
    app.insert_block_at(blocks, "wait", [99])
    assert blocks[-1]["def"] == "wait"
    print("OK v1-ui: insert_block_at (root, nested, append, clamp)")


def test_palette_and_workspace_are_draggable():
    state = _fresh_state()
    palette = app.build_palette(state)
    draggables = [c for c in palette.controls
                  if isinstance(c, ft.Draggable)]
    assert draggables, "palette buttons must be Draggable"
    assert all(d.group == "pys-blocks" for d in draggables)
    assert {d.data for d in draggables} == {b.id for b in blocks_mod.BLOCKS}
    assert all(d.content_feedback is not None for d in draggables)
    state.project["blocks"] = sample_blocks()
    rows = app.build_workspace_rows(state, state.project["blocks"], [], None)
    targets = [r for r in rows if isinstance(r, ft.DragTarget)]
    assert targets, "workspace rows need DragTarget drop zones"
    assert all(isinstance(t.content, ft.Draggable) for t in targets)
    zone = app._end_drop_zone(state)
    assert isinstance(zone, ft.DragTarget)
    print(f"OK v1-ui: {len(draggables)} draggable palette blocks, "
          f"{len(targets)} row drop targets + end zone")


# --------------------------------------------- Task 4: FilePicker fallback
def test_filepicker_fallback_no_crash():
    async def run():
        state = _fresh_state()
        state.project["blocks"] = sample_blocks()
        page = FakePage()
        await app.render(page, state)
        # FakePage has no real picker: all three must fall back to the
        # projects-folder dialogs instead of crashing.
        await app.on_save(None)
        await app.on_load(None)
        await app.on_export(None)
        await app.on_export_windows(None)
        assert page.dialogs, "fallback dialogs should have opened"
        print("OK v1-ui: save/load/export/windows-export fall back "
              "with FakePage (no crash)")
    asyncio.run(run())


def test_render_tree_has_no_filepicker():
    """Regression (2026-12-01): an ft.FilePicker sent to the client makes
    BOTH the Windows and the Android build show a red 'Unknown control:
    FilePicker' error and a blank window. render() must never put one in
    the tree — save/open/export always use the projects-folder dialogs."""
    async def run():
        state = _fresh_state()
        state.project["blocks"] = sample_blocks()
        page = FakePage()
        await app.render(page, state)
        assert state.file_picker is None, "file_picker must stay None"
        src = Path(app.__file__).read_text(encoding="utf-8")
        assert "ft.FilePicker(" not in src, \
            "main.py must not construct ft.FilePicker"
        seen = set()
        stack = list(page.added) + list(page.overlay)
        while stack:
            ctrl = stack.pop()
            if id(ctrl) in seen or not isinstance(ctrl, ft.Control):
                continue
            seen.add(id(ctrl))
            assert not isinstance(ctrl, ft.FilePicker), \
                "FilePicker in rendered tree — client rejects it"
            for value in vars(ctrl).values():
                if isinstance(value, ft.Control):
                    stack.append(value)
                elif isinstance(value, (list, tuple)):
                    stack.extend(v for v in value
                                 if isinstance(v, ft.Control))
        print("OK v1-ui: rendered tree has no FilePicker (regression)")
    asyncio.run(run())


# --------------------------------------------- Task 5: Windows-app export
def test_windows_export_zip_contents():
    state = _fresh_state()
    state.project["blocks"] = sample_blocks()
    data = app.build_windows_export_zip(state)
    assert data[:2] == b"PK", "must be a ZIP file"
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        assert names == ["main.py", "requirements.txt", "build.bat",
                         "README.txt"], names
        main_py = zf.read("main.py").decode("utf-8")
        compile(main_py, "main.py", "exec")
        assert "sprite.move(10)" in main_py
        assert zf.read("requirements.txt").decode("utf-8").strip() == \
            "flet==1.1.4"
        build_bat = zf.read("build.bat").decode("utf-8")
        assert 'flet build windows --project PyS --product "PyS" ' \
            '--org dev.pys' in build_bat
        readme = zf.read("README.txt").decode("utf-8")
        assert "Flutter SDK" in readme
        assert "not a finished .exe" in readme
        assert "exe واقعی" in readme or "فایل exe" in readme
    print("OK v1-ui: Windows export ZIP has main.py/requirements/build.bat/"
          "README (honest: needs Flutter SDK)")


def test_windows_export_fallback_writes_zip():
    async def run():
        state = _fresh_state()
        state.project["blocks"] = sample_blocks()
        # the fallback action writes into projects/ — exercise it with a
        # monkeypatched projects_dir so the repo stays clean
        real_dir = project.projects_dir
        with tempfile.TemporaryDirectory() as tmp:
            project.projects_dir = lambda base=None: Path(tmp)
            try:
                await app.export_windows_action(state, "win-test")
            finally:
                project.projects_dir = real_dir
            path = Path(tmp) / "win-test.zip"
            assert path.exists(), "fallback must write the ZIP"
            with zipfile.ZipFile(path) as zf:
                assert zf.namelist() == ["main.py", "requirements.txt",
                                         "build.bat", "README.txt"]
        print("OK v1-ui: Windows export fallback writes a valid ZIP")
    asyncio.run(run())


if __name__ == "__main__":
    test_old_format_migration()
    test_default_project_v1()
    test_sprite_add_select_duplicate_delete()
    test_stage_renders_all_sprites()
    test_scene_switch_changes_stage_background()
    test_costume_cycling()
    test_codegen_multi_sprite()
    test_sound_wav_generation()
    test_sound_callback_wiring()
    test_sound_player_no_crash_without_audio()
    test_drag_helpers_move()
    test_drag_helpers_insert()
    test_palette_and_workspace_are_draggable()
    test_filepicker_fallback_no_crash()
    test_windows_export_zip_contents()
    test_windows_export_fallback_writes_zip()
    print("ALL V1 UI TESTS PASSED")

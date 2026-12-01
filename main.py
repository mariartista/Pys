"""PyS v1.0 — Scratch-like block editor with Python output (Flet app).

One codebase builds BOTH:
    flet build windows   -> PyS.exe
    flet build apk       -> PyS.apk
Run locally:  .venv/bin/python main.py   (or:  flet run)
Default language: Persian (fa).

v1.0 UI features: multiple sprites + scenes + costumes, real sounds
(pygame mixer — flet 1.1.4 has NO ft.Audio control), real drag-and-drop,
system FilePicker for save/open/export, in-app Windows-app export (ZIP).
"""
from __future__ import annotations

import asyncio
import copy
import io
import json
import math
import os
import random
import struct
import sys
import tempfile
import time
import traceback
import wave
import zipfile
from pathlib import Path

import flet as ft

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pys.core import blocks as blocks_mod  # noqa: E402
from pys.core import codegen, i18n, libs, project  # noqa: E402

STAGE_W, STAGE_H = 480, 360

# Preset costume emoji+colour pairs (picker offers these).
COSTUME_PRESETS = [
    ("🐱", "#FFA500"), ("😺", "#4C97FF"), ("🐶", "#C68A4B"),
    ("🦊", "#E8734A"), ("🐰", "#E8E8E8"), ("🐸", "#59C059"),
    ("🦁", "#FFBF00"), ("🐼", "#9E9E9E"),
]

# Preset scene background colours (add-scene dialog offers these).
SCENE_COLORS = ["#FFFFFF", "#BFE3FF", "#C8F7C5", "#FFF3B0",
                "#FFD6E8", "#E6E6FA", "#D8CFC0"]

# Distinct tone per sound name: (kind, freq_start, freq_end, seconds).
SOUND_SPECS = {
    "Meow": ("sine", 660.0, 660.0, 0.5),
    "Pop": ("sine", 1200.0, 1200.0, 0.12),
    "Laser": ("sweep", 1800.0, 900.0, 0.4),
    "Clap": ("noise", 0.0, 0.0, 0.15),
    "Boing": ("sweep", 200.0, 800.0, 0.5),
}


def _write_tone_wav(path, kind, f0, f1, secs):
    """Synthesise one tone as a 16-bit mono WAV (stdlib only)."""
    rate = 22050
    n = max(1, int(rate * secs))
    frames = bytearray()
    fade = min(n // 10, 2000)
    for i in range(n):
        t = i / rate
        if kind == "noise":
            sample = random.uniform(-1.0, 1.0)
        else:
            freq = f0 + (f1 - f0) * i / max(1, n - 1)
            sample = math.sin(2.0 * math.pi * freq * t)
        if fade:
            if i < fade:
                sample *= i / fade
            elif i >= n - fade:
                sample *= (n - i) / fade
        frames += struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(bytes(frames))


class SoundPlayer:
    """Plays the named PyS tones.

    flet 1.1.4 ships NO ft.Audio control, so in-app playback uses the
    pygame mixer (pygame is a bundled PyS dependency). On a platform
    where the mixer cannot start, play() returns False and the app
    keeps working (the sound is still printed, as in v0.1).
    """

    def __init__(self):
        self._dir = Path(tempfile.mkdtemp(prefix="pys-sounds-"))
        self._cache: dict[str, str] = {}
        self.volume = 1.0

    def wav_path(self, name: str) -> str:
        cached = self._cache.get(name)
        if cached and Path(cached).exists():
            return cached
        spec = SOUND_SPECS.get(name, ("sine", 440.0, 440.0, 0.3))
        path = self._dir / f"{name}.wav"
        _write_tone_wav(path, *spec)
        self._cache[name] = str(path)
        return str(path)

    def play(self, name: str) -> bool:
        path = self.wav_path(name)
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050)
            sound = pygame.mixer.Sound(path)
            sound.set_volume(self.volume)
            sound.play()
            return True
        except Exception as exc:  # noqa: BLE001 - audio is best-effort
            print(f"[PyS sound] could not play {name}: {exc}")
            return False

    def set_volume(self, value) -> None:
        self.volume = max(0.0, min(1.0, float(value) / 100.0))

    def stop(self) -> None:
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.stop()
        except Exception:  # noqa: BLE001 - audio is best-effort
            pass


# ------------------------------------------------------------------ runtime
class RuntimeSprite:
    """Live sprite state for the in-app stage preview."""

    def __init__(self, sprite: dict | None = None):
        sprite = sprite or {}
        self._source = sprite
        self.name = sprite.get("name", "Cat")
        self.x = float(sprite.get("x", 0))
        self.y = float(sprite.get("y", 0))
        self.direction = float(sprite.get("direction", 90))
        self.size = float(sprite.get("size", 100))
        self.visible = True
        self.costume = int(sprite.get("costume", 0))
        self.costumes = sprite.get("costumes") or \
            copy.deepcopy(project.DEFAULT_COSTUMES)
        self.say_text = ""
        self.volume = 100
        self.vars: dict = {}
        self.stopped = False
        self.functions: dict = {}
        self.timer_start = time.monotonic()
        self.answer = ""
        self.all_sprites: list = []

    def touching_edge(self):
        """True when the sprite is at the 480x360 stage edge."""
        return abs(self.x) >= 240 or abs(self.y) >= 180

    def touching_sprite(self, name):
        """True if a sprite called `name` is within 50px of this one."""
        for other in self.all_sprites:
            if other.name == name and math.hypot(
                    other.x - self.x, other.y - self.y) <= 50:
                return True
        return False

    def reset(self, sprite: dict | None = None):
        self.__init__(sprite)


def _safe_eval(expr: str, sprite: RuntimeSprite):
    """Evaluate a tiny expression (numbers, vars, x/y, comparisons)."""
    namespace = {"x": sprite.x, "y": sprite.y, "direction": sprite.direction,
                 "size": sprite.size, **sprite.vars,
                 "timer": time.monotonic() - sprite.timer_start,
                 "answer": sprite.answer}
    return eval(expr, {"__builtins__": {}}, namespace)  # noqa: S307


def _sanitize_name(name: object, default: str = "my_func") -> str:
    """Make a function name safe as a Python identifier."""
    name = str(name).strip() or default
    name = "".join(c if (c.isalnum() or c == "_") else "_" for c in name)
    if name and name[0].isdigit():
        name = "var_" + name
    return name or default


async def execute_blocks(instances: list, sprite: RuntimeSprite,
                         emit=None, max_forever: int = 100,
                         on_sound=None):
    """Interpret block instances against the live sprite.

    emit() is an async callback called after every visible action so the
    UI can redraw the stage. `forever` is capped at max_forever rounds
    inside the app (the exported .py has a real infinite loop).
    on_sound(kind, value) is an optional async callback for the sound
    blocks: ("play", name), ("volume", percent), ("stop", None).
    """
    async def _emit():
        if emit is not None:
            await emit()

    for inst in instances:
        if sprite.stopped:
            return
        block_id = inst["def"]
        p = dict(inst.get("params", {}))
        children = inst.get("children", [])
        if block_id == "when_flag" or block_id == "when_key":
            continue
        elif block_id == "move":
            steps = float(p.get("steps", 10))
            rad = math.radians(90 - sprite.direction)
            sprite.x += steps * math.cos(rad)
            sprite.y += steps * math.sin(rad)
            sprite.x = max(-240, min(240, sprite.x))
            sprite.y = max(-180, min(180, sprite.y))
            await _emit()
            await asyncio.sleep(0.15)
        elif block_id == "turn_right":
            sprite.direction = (sprite.direction + float(p.get("degrees", 15))) % 360
            await _emit()
        elif block_id == "turn_left":
            sprite.direction = (sprite.direction - float(p.get("degrees", 15))) % 360
            await _emit()
        elif block_id == "goto_xy":
            sprite.x = max(-240, min(240, float(p.get("x", 0))))
            sprite.y = max(-180, min(180, float(p.get("y", 0))))
            await _emit()
        elif block_id == "glide_xy":
            sx, sy = sprite.x, sprite.y
            secs = float(p.get("secs", 1))
            steps = max(1, int(secs * 10))
            for i in range(1, steps + 1):
                sprite.x = sx + (float(p.get("x", 100)) - sx) * i / steps
                sprite.y = sy + (float(p.get("y", 0)) - sy) * i / steps
                await _emit()
                await asyncio.sleep(secs / steps)
        elif block_id == "change_x":
            sprite.x = max(-240, min(240, sprite.x + float(p.get("dx", 10))))
            await _emit()
        elif block_id == "change_y":
            sprite.y = max(-180, min(180, sprite.y + float(p.get("dy", 10))))
            await _emit()
        elif block_id == "set_direction":
            sprite.direction = float(p.get("degrees", 90)) % 360
            await _emit()
        elif block_id == "say":
            sprite.say_text = str(p.get("text", ""))
            await _emit()
        elif block_id == "say_for":
            sprite.say_text = str(p.get("text", ""))
            await _emit()
            await asyncio.sleep(float(p.get("secs", 2)))
            sprite.say_text = ""
            await _emit()
        elif block_id == "show":
            sprite.visible = True
            await _emit()
        elif block_id == "hide":
            sprite.visible = False
            sprite.say_text = ""
            await _emit()
        elif block_id == "change_size":
            sprite.size = max(10, sprite.size + float(p.get("amount", 10)))
            await _emit()
        elif block_id == "set_size":
            sprite.size = max(10, float(p.get("size", 100)))
            await _emit()
        elif block_id == "next_costume":
            sprite.costume = (sprite.costume + 1) % max(
                1, len(getattr(sprite, "costumes", [])))
            sprite._source["costume"] = sprite.costume
            await _emit()
        elif block_id == "play_sound":
            sound_name = str(p.get("sound", "Meow"))
            print(f"[PyS sound] {sound_name}")
            if on_sound is not None:
                await on_sound("play", sound_name)
        elif block_id == "set_volume":
            sprite.volume = float(p.get("volume", 100))
            if on_sound is not None:
                await on_sound("volume", sprite.volume)
        elif block_id == "stop_sounds":
            if on_sound is not None:
                await on_sound("stop", None)
        elif block_id == "wait":
            await asyncio.sleep(float(p.get("secs", 1)))
        elif block_id == "repeat":
            for _ in range(int(float(p.get("times", 4)))):
                await execute_blocks(children, sprite, emit, max_forever,
                                     on_sound)
                if sprite.stopped:
                    return
        elif block_id == "forever":
            for _ in range(max_forever):
                await execute_blocks(children, sprite, emit, max_forever,
                                     on_sound)
                if sprite.stopped:
                    return
        elif block_id == "if":
            try:
                cond = bool(_safe_eval(str(p.get("condition", "True")), sprite))
            except Exception:
                cond = False
            if cond:
                await execute_blocks(children, sprite, emit, max_forever,
                                     on_sound)
        elif block_id == "if_else":
            try:
                cond = bool(_safe_eval(str(p.get("condition", "True")), sprite))
            except Exception:
                cond = False
            if cond:
                await execute_blocks(children, sprite, emit, max_forever,
                                     on_sound)
            else:
                await execute_blocks(inst.get("else_children", []), sprite,
                                     emit, max_forever, on_sound)
        elif block_id == "touching_edge":
            if sprite.touching_edge():
                await execute_blocks(children, sprite, emit, max_forever,
                                     on_sound)
        elif block_id == "touching_sprite":
            if sprite.touching_sprite(str(p.get("other", "Cat"))):
                await execute_blocks(children, sprite, emit, max_forever,
                                     on_sound)
        elif block_id == "ask":
            text = str(p.get("text", "اسمت چیه؟"))
            state = globals().get("STATE")
            page = getattr(state, "page", None) if state is not None else None
            if page is None:
                # Headless (tests / no window): no blocking, empty answer.
                sprite.answer = ""
                sprite.vars["answer"] = ""
            else:
                loop = asyncio.get_running_loop()
                future = loop.create_future()
                answer_field = ft.TextField(label=text, autofocus=True)

                def _on_ok(e):
                    if not future.done():
                        future.set_result(answer_field.value or "")

                def _on_dismiss(e):
                    if not future.done():
                        future.set_result("")

                dlg = ft.AlertDialog(
                    title=ft.Text(text),
                    content=answer_field,
                    actions=[ft.FilledButton("تأیید", on_click=_on_ok)],
                    on_dismiss=_on_dismiss,
                )
                try:
                    await open_dialog(state, dlg)
                except Exception:
                    page.overlay.append(dlg)
                    dlg.open = True
                    page.update()
                result = await future
                close_dialog(state)
                sprite.answer = str(result)
                sprite.vars["answer"] = str(result)
        elif block_id == "reset_timer":
            sprite.timer_start = time.monotonic()
        elif block_id == "list_add":
            list_name = str(p.get("list", "لیست"))
            cur = sprite.vars.get(list_name)
            if not isinstance(cur, list):
                cur = []
                sprite.vars[list_name] = cur
            raw = str(p.get("value", "1"))
            try:
                cur.append(int(raw))
            except ValueError:
                try:
                    cur.append(float(raw))
                except ValueError:
                    cur.append(raw)
        elif block_id == "list_remove":
            list_name = str(p.get("list", "لیست"))
            cur = sprite.vars.get(list_name)
            if isinstance(cur, list):
                try:
                    idx = int(float(p.get("index", 1))) - 1
                except (TypeError, ValueError):
                    idx = 0
                if 0 <= idx < len(cur):
                    cur.pop(idx)
        elif block_id == "list_clear":
            cur = sprite.vars.get(str(p.get("list", "لیست")))
            if isinstance(cur, list):
                cur.clear()
        elif block_id == "list_length":
            cur = sprite.vars.get(str(p.get("list", "لیست")))
            sprite.vars[str(p.get("var", "طول"))] = (
                len(cur) if isinstance(cur, list) else 0)
        elif block_id == "define_function":
            name = _sanitize_name(p.get("name", "my_func"))
            sprite.functions[name] = list(children)
        elif block_id == "call_function":
            name = _sanitize_name(p.get("name", "my_func"))
            fn_children = sprite.functions.get(name)
            if fn_children:
                await execute_blocks(fn_children, sprite, emit, max_forever,
                                     on_sound)
        elif block_id == "stop_all":
            sprite.stopped = True
            return
        elif block_id == "set_var":
            var = str(p.get("var", "x"))
            try:
                sprite.vars[var] = float(str(p.get("value", "0")))
            except ValueError:
                sprite.vars[var] = str(p.get("value", "0"))
        elif block_id == "change_var":
            var = str(p.get("var", "x"))
            sprite.vars[var] = sprite.vars.get(var, 0) + float(p.get("amount", 1))
        elif block_id == "show_var":
            print(p.get("var", ""), "=", sprite.vars.get(str(p.get("var", "")), 0))
        elif block_id == "set_random":
            sprite.vars[str(p.get("var", "x"))] = random.randint(
                int(p.get("min", 1)), int(p.get("max", 10)))
        elif block_id == "op_add":
            try:
                a = _safe_eval(str(p.get("a", "0")), sprite)
                b = _safe_eval(str(p.get("b", "0")), sprite)
                sprite.vars[str(p.get("var", "x"))] = a + b
            except Exception:
                sprite.vars[str(p.get("var", "x"))] = 0
        elif block_id == "print_text":
            print(p.get("text", ""))


# ------------------------------------------------------------ drag helpers
def _node_at(blocks_list: list, path: list) -> list:
    """The child list addressed by `path` (indices into nested blocks)."""
    node = blocks_list
    for idx in path:
        node = node[idx]["children"]
    return node


def move_block_to(blocks_list: list, from_path, to_path) -> dict:
    """Move the block at `from_path` to just before `to_path`.

    Paths are index lists from the root; the last element of `to_path`
    is the destination index inside its parent list. Moving a block
    inside itself (or onto itself) raises ValueError.
    """
    from_path = list(from_path)
    to_path = list(to_path)
    if not from_path or not to_path:
        raise ValueError("move_block_to needs non-empty from/to paths")
    if to_path[:len(from_path)] == from_path:
        raise ValueError("cannot move a block inside itself")
    from_parent = _node_at(blocks_list, from_path[:-1])
    block = from_parent.pop(from_path[-1])
    to_parent = _node_at(blocks_list, to_path[:-1])
    dest = to_path[-1]
    if to_parent is from_parent and from_path[-1] < dest:
        dest -= 1
    dest = max(0, min(dest, len(to_parent)))
    to_parent.insert(dest, block)
    return block


def insert_block_at(blocks_list: list, block_id: str, position_path) -> dict:
    """Insert a fresh block instance at `position_path`.

    The last element of `position_path` is the index inside its parent
    list; an empty path appends at the root.
    """
    position_path = list(position_path)
    inst = blocks_mod.new_instance(block_id)
    if not position_path:
        blocks_list.append(inst)
        return inst
    parent = _node_at(blocks_list, position_path[:-1])
    dest = max(0, min(position_path[-1], len(parent)))
    parent.insert(dest, inst)
    return inst


# ------------------------------------------------------------------- state
class AppState:
    def __init__(self):
        self.project = project.default_project("fa")
        self.lang = "fa"
        self.target: list = []  # path of indices into nested blocks; [] = root
        self.runtimes: list = []
        self.runtime: RuntimeSprite | None = None
        self.running = False
        self.file_picker = None
        self.sound_player = None
        # UI refs (filled by render)
        self.page: ft.Page | None = None
        self.code_field: ft.TextField | None = None
        self.sprite_dot: ft.Container | None = None
        self.sprite_dots: list = []
        self.say_bubble: ft.Text | None = None
        self.stage_box: ft.Container | None = None
        self.pos_label: ft.Text | None = None
        self.sync_runtimes()

    def t(self, key: str) -> str:
        return i18n.get_string(self.lang, key)

    def sync_runtimes(self):
        """Keep one RuntimeSprite per project sprite, preserving live
        state (position etc.) for sprites whose dict did not change."""
        sprites = self.project.get("sprites") or \
            [self.project.get("sprite") or {}]
        while len(self.runtimes) < len(sprites):
            idx = len(self.runtimes)
            self.runtimes.append(RuntimeSprite(sprites[idx]))
        del self.runtimes[len(sprites):]
        for idx, sprite in enumerate(sprites):
            if self.runtimes[idx]._source is not sprite:
                self.runtimes[idx] = RuntimeSprite(sprite)
        active = self.project.get("active_sprite", 0)
        if not isinstance(active, int) or not 0 <= active < len(self.runtimes):
            active = 0
            self.project["active_sprite"] = active
        self.runtime = self.runtimes[active]
        for rt in self.runtimes:
            rt.all_sprites = self.runtimes

    def active_sprite_dict(self) -> dict:
        sprites = self.project.get("sprites") or \
            [self.project.get("sprite") or {}]
        idx = self.project.get("active_sprite", 0)
        if not isinstance(idx, int) or not 0 <= idx < len(sprites):
            idx = 0
        return sprites[idx]

    def active_scene(self) -> dict:
        scenes = self.project.get("scenes") or [{"color": "#FFFFFF"}]
        idx = self.project.get("active_scene", 0)
        if not isinstance(idx, int) or not 0 <= idx < len(scenes):
            idx = 0
        return scenes[idx]

    def target_list(self) -> list:
        node = self.project["blocks"]
        for idx in self.target:
            node = node[idx]["children"]
        return node

    def target_name(self) -> str:
        if not self.target:
            return self.t("target_root")
        node = self.project["blocks"]
        name = ""
        params: dict = {}
        for idx in self.target:
            inst = node[idx]
            name = blocks_mod.BY_ID[inst["def"]].label_key
            params = inst["params"]
            node = inst["children"]
        return i18n.block_label(self.lang, name, params)

    def generated_code(self) -> str:
        sprites = self.project.get("sprites") or \
            [self.project.get("sprite") or {}]
        return codegen.generate_code(
            self.project["blocks"], self.project.get("sprite"),
            filename="my_project.py", sprites=sprites,
            scene=self.active_scene(),
            active_sprite=self.project.get("active_sprite", 0))


STATE = AppState()


# ------------------------------------------------- sprite / scene helpers
def _costume_display(rt: RuntimeSprite):
    """(emoji, colour) of a runtime sprite's active costume."""
    costumes = getattr(rt, "costumes", None) or project.DEFAULT_COSTUMES
    idx = rt.costume % max(1, len(costumes))
    costume = costumes[idx]
    return costume.get("emoji", "🐱"), costume.get("color", "#FFA500")


def _new_sprite_dict(name: str, index: int) -> dict:
    """A fresh sprite dict; costume pair varies with the sprite index."""
    pair = COSTUME_PRESETS[(2 * index) % len(COSTUME_PRESETS)]
    pair2 = COSTUME_PRESETS[(2 * index + 1) % len(COSTUME_PRESETS)]
    return {
        "name": name, "x": 0, "y": 0, "direction": 90, "size": 100,
        "costume": 0,
        "costumes": [
            {"name": "costume1", "emoji": pair[0], "color": pair[1]},
            {"name": "costume2", "emoji": pair2[0], "color": pair2[1]},
        ],
    }


def add_sprite(state: AppState) -> int:
    sprites = state.project["sprites"]
    index = len(sprites)
    sprites.append(_new_sprite_dict(f"Sprite {index + 1}", index))
    state.project["active_sprite"] = index
    state.sync_runtimes()
    return index


def duplicate_sprite(state: AppState, idx: int) -> int:
    sprites = state.project["sprites"]
    clone = copy.deepcopy(sprites[idx])
    clone["name"] = sprites[idx].get("name", "Sprite") + " copy"
    # copy the live position/size/costume too (the dict may lag the run)
    if 0 <= idx < len(state.runtimes):
        rt = state.runtimes[idx]
        clone["x"], clone["y"] = rt.x, rt.y
        clone["direction"], clone["size"] = rt.direction, rt.size
        clone["costume"] = rt.costume
    sprites.insert(idx + 1, clone)
    state.project["active_sprite"] = idx + 1
    state.sync_runtimes()
    return idx + 1


def delete_sprite(state: AppState, idx: int) -> bool:
    """Delete a sprite; False when it is the last one (kept)."""
    sprites = state.project["sprites"]
    if len(sprites) <= 1:
        return False
    del sprites[idx]
    active = state.project.get("active_sprite", 0)
    if active >= len(sprites):
        active = len(sprites) - 1
    elif active > idx:
        active -= 1
    state.project["active_sprite"] = active
    state.sync_runtimes()
    return True


def select_sprite(state: AppState, idx: int) -> None:
    sprites = state.project["sprites"]
    if 0 <= idx < len(sprites):
        state.project["active_sprite"] = idx
        state.sync_runtimes()


def select_costume(state: AppState, idx: int) -> None:
    sprite = state.active_sprite_dict()
    costumes = sprite.get("costumes") or []
    if 0 <= idx < len(costumes):
        sprite["costume"] = idx
        state.runtime.costume = idx


def add_costume_from_preset(state: AppState, emoji: str, color: str) -> int:
    """Add a preset costume to the active sprite (or select it if the
    emoji is already there); returns the costume index."""
    sprite = state.active_sprite_dict()
    costumes = sprite.setdefault("costumes", [])
    for i, costume in enumerate(costumes):
        if costume.get("emoji") == emoji:
            select_costume(state, i)
            return i
    costumes.append({"name": f"costume{len(costumes) + 1}",
                     "emoji": emoji, "color": color})
    select_costume(state, len(costumes) - 1)
    return len(costumes) - 1


def add_scene(state: AppState, name: str, color: str) -> int:
    scenes = state.project["scenes"]
    scenes.append({"name": name or f"Scene {len(scenes) + 1}",
                   "color": color})
    state.project["active_scene"] = len(scenes) - 1
    return len(scenes) - 1


# ------------------------------------------------------------- stage helpers
def sprite_left_top_for(rt: RuntimeSprite):
    size = max(10, rt.size)
    d = max(24, int(40 * size / 100))
    left = STAGE_W // 2 + int(rt.x) - d // 2
    top = STAGE_H // 2 - int(rt.y) - d // 2
    return left, top, d


def sprite_left_top(state: AppState):
    return sprite_left_top_for(state.runtime)


async def refresh_stage(state: AppState):
    if state.page is None:
        return
    for i, rt in enumerate(state.runtimes):
        if i >= len(state.sprite_dots):
            continue
        dot = state.sprite_dots[i]
        left, top, d = sprite_left_top_for(rt)
        dot.left = left
        dot.top = top
        dot.width = d
        dot.height = d
        emoji, color = _costume_display(rt)
        dot.bgcolor = color
        if dot.content is not None:
            dot.content.value = emoji
        dot.visible = rt.visible
    rt = state.runtime
    left, top, d = sprite_left_top_for(rt)
    if state.say_bubble is not None:
        state.say_bubble.value = rt.say_text
        state.say_bubble.visible = bool(rt.say_text)
        state.say_bubble.left = min(left + d + 4, STAGE_W - 120)
        state.say_bubble.top = max(4, top - 8)
    if state.pos_label is not None:
        state.pos_label.value = (
            f"x: {rt.x:.0f}   y: {rt.y:.0f}   "
            f"direction: {rt.direction:.0f}°   "
            f"size: {rt.size:.0f}%")
    if state.stage_box is not None:
        state.stage_box.bgcolor = state.active_scene().get("color", "#FFFFFF")
    state.page.update()


def refresh_code(state: AppState):
    if state.code_field is not None:
        state.code_field.value = state.generated_code()


async def _handle_sound_event(state: AppState, kind: str, value):
    """Route an interpreter sound event to the SoundPlayer."""
    player = state.sound_player
    if player is None:
        player = SoundPlayer()
        state.sound_player = player
    if kind == "play":
        player.play(str(value))
    elif kind == "volume":
        player.set_volume(value)
    elif kind == "stop":
        player.stop()


# ------------------------------------------------------------------ UI build
def _param_change_handler(inst, param):
    async def handler(e):
        await on_param_change(inst, param, e.control.value)
    return handler


def param_editor(state: AppState, inst: dict, param, on_change):
    """A small editor for one block parameter."""
    value = inst["params"].get(param.name, param.default)
    if param.kind == "choice":
        return ft.Dropdown(
            value=str(value),
            options=[ft.dropdown.Option(c, c) for c in param.choices],
            width=110, text_size=12,
            on_select=_param_change_handler(inst, param),
        )
    return ft.TextField(
        value=str(value), width=80 if param.kind == "number" else 110,
        text_size=12, dense=True,
        on_change=_param_change_handler(inst, param),
    )


def _move_handler(path, idx, delta):
    async def handler(e):
        await on_move(path, idx, delta)
    return handler


def _delete_handler(path, idx):
    async def handler(e):
        await on_delete(path, idx)
    return handler


def _target_handler(here):
    async def handler(e):
        await on_set_target(here)
    return handler


def _drop_handler(position_path):
    async def handler(e):
        await on_drop(e, position_path)
    return handler


async def on_drop(e, position_path):
    """A palette block or a workspace row was dropped on a target.

    position_path is the absolute path to insert/move before, or None
    for the end-of-list drop zone (append to the current target list).
    """
    state = STATE
    src = getattr(e, "src", None)
    data = getattr(src, "data", None) if src is not None else None
    try:
        if isinstance(data, str):
            # a palette block: insert a fresh instance
            if position_path is None:
                dest = state.target + [len(state.target_list())]
            else:
                dest = list(position_path)
            insert_block_at(state.project["blocks"], data, dest)
        elif isinstance(data, (list, tuple)) and len(data) == 2 \
                and data[0] == "move":
            if position_path is None:
                dest = state.target + [len(state.target_list())]
            else:
                dest = list(position_path)
            move_block_to(state.project["blocks"], list(data[1]), dest)
        else:
            return
    except (ValueError, IndexError, KeyError):
        return  # illegal drop (e.g. a block onto itself): ignore
    refresh_code(state)
    await render(state.page, state)


def build_workspace_rows(state: AppState, instances: list, path: list,
                         page: ft.Page):
    rows: list = []
    for idx, inst in enumerate(instances):
        definition = blocks_mod.BY_ID.get(inst["def"])
        if definition is None:
            continue
        label = i18n.block_label(state.lang, definition.label_key,
                                 inst["params"])
        editors = [param_editor(state, inst, p, on_param_change)
                   for p in definition.params]
        here = path + [idx]
        is_target = state.target == here
        row = ft.Container(
            bgcolor=definition.color,
            border_radius=8,
            padding=6,
            content=ft.Column([
                ft.Row([
                    ft.Text(label, size=13, color="white", weight="bold",
                            expand=True),
                    *editors,
                ], wrap=True),
                ft.Row([
                    ft.TextButton(state.t("btn_up"), on_click=_move_handler(path, idx, -1)),
                    ft.TextButton(state.t("btn_down"), on_click=_move_handler(path, idx, 1)),
                    ft.TextButton(state.t("btn_delete"), on_click=_delete_handler(path, idx)),
                    ft.TextButton(
                        state.t("btn_inside"),
                        on_click=_target_handler(here),
                    ) if definition.container else ft.Text(""),
                    ft.Text("◉ " + state.t("target") if is_target else "",
                           size=11, color="white"),
                ], spacing=2),
            ], spacing=2),
        )
        # drag the row to move it; drop another block here to insert before
        draggable = ft.Draggable(
            group="pys-blocks",
            data=("move", tuple(here)),
            content=row,
            content_feedback=ft.Container(
                content=ft.Text(label, size=13, color="white",
                                weight="bold"),
                bgcolor=definition.color, padding=8, border_radius=8,
                opacity=0.85),
        )
        rows.append(ft.DragTarget(
            group="pys-blocks", content=draggable,
            on_accept=_drop_handler(here)))
        if inst.get("children"):
            child_rows = build_workspace_rows(state, inst["children"], here, page)
            rows.append(ft.Container(content=ft.Column(child_rows, spacing=4),
                                     margin=ft.Margin.only(left=24)))
    return rows


def _end_drop_zone(state: AppState):
    label = "بلوک را اینجا رها کن" if state.lang == "fa" \
        else "Drop a block here"
    return ft.DragTarget(
        group="pys-blocks",
        content=ft.Container(
            content=ft.Text("＋ " + label, size=12, color="grey"),
            padding=10, alignment=ft.Alignment(0, 0),
            border=ft.Border.all(1, "#CCCCCC"), border_radius=8),
        on_accept=_drop_handler(None))


async def on_param_change(inst, param, raw_value):
    state = STATE
    if param.kind == "number":
        try:
            inst["params"][param.name] = float(raw_value)
            if float(raw_value) == int(float(raw_value)):
                inst["params"][param.name] = int(float(raw_value))
        except (TypeError, ValueError):
            inst["params"][param.name] = param.default
    else:
        inst["params"][param.name] = raw_value
    refresh_code(state)
    if state.page is not None:
        state.page.update()


async def on_move(path, idx, delta):
    state = STATE
    node = state.project["blocks"]
    for i in path:
        node = node[i]["children"]
    new_idx = idx + delta
    if 0 <= new_idx < len(node):
        node[idx], node[new_idx] = node[new_idx], node[idx]
    await render(state.page, state)


async def on_delete(path, idx):
    state = STATE
    node = state.project["blocks"]
    for i in path:
        node = node[i]["children"]
    del node[idx]
    if state.target and state.target[:len(path) + 1] == path + [idx]:
        state.target = []
    await render(state.page, state)


async def on_set_target(here):
    STATE.target = list(here)
    await render(STATE.page, STATE)


async def on_add_block(block_id: str):
    state = STATE
    state.target_list().append(blocks_mod.new_instance(block_id))
    refresh_code(state)
    await render(state.page, state)


async def on_run(e):
    state = STATE
    if state.running:
        return
    state.running = True
    for i, rt in enumerate(state.runtimes):
        rt.reset(state.project["sprites"][i])
        rt.stopped = False
        rt.all_sprites = state.runtimes
    await refresh_stage(state)

    async def emit():
        await refresh_stage(state)

    async def on_sound(kind, value):
        await _handle_sound_event(state, kind, value)

    await execute_blocks(state.project["blocks"], state.runtime, emit,
                         on_sound=on_sound)
    state.runtime.say_text = ""
    await refresh_stage(state)
    state.running = False
    show_snack(state, state.t("run_done"))


async def on_stop(e):
    """Stop a running script (sets the flag the interpreter checks)."""
    for rt in STATE.runtimes:
        rt.stopped = True
    await refresh_stage(STATE)


async def on_clear(e):
    """Empty the current workspace list (root, or the open container)."""
    state = STATE
    state.target_list().clear()
    state.target = []
    state.runtime.reset(state.project["sprite"])
    refresh_code(state)
    await render(state.page, state)


def show_snack(state: AppState, message: str):
    if state.page is None:
        return
    snack = ft.SnackBar(ft.Text(message))
    state.page.overlay.append(snack)
    snack.open = True
    state.page.update()


async def on_language_change(e):
    state = STATE
    state.lang = e.control.value
    state.project["language"] = state.lang
    await render(state.page, state)


# ------------------------------------------------------------ file picking
class _PickerUnavailable(Exception):
    """The system FilePicker could not be used (headless / no page /
    platform error) — callers fall back to the projects-folder dialogs."""


async def _picker_save_file(state: AppState, *, title: str, file_name: str,
                            data: bytes, ext: str):
    """Open the system save dialog; returns the chosen path or None
    when the user cancels. Raises _PickerUnavailable on any failure."""
    picker = getattr(state, "file_picker", None)
    if picker is None:
        raise _PickerUnavailable()
    try:
        return await picker.save_file(
            dialog_title=title, file_name=file_name,
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=[ext], src_bytes=data)
    except Exception as exc:
        raise _PickerUnavailable() from exc


async def _picker_pick_file(state: AppState, *, title: str, ext: str):
    """Open the system pick dialog; returns ("path", path) or
    ("bytes", data), or None when the user cancels."""
    picker = getattr(state, "file_picker", None)
    if picker is None:
        raise _PickerUnavailable()
    try:
        files = await picker.pick_files(
            dialog_title=title, file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=[ext], with_data=True)
    except Exception as exc:
        raise _PickerUnavailable() from exc
    if not files:
        return None
    picked = files[0]
    if getattr(picked, "path", None):
        return ("path", picked.path)
    if getattr(picked, "bytes", None):
        return ("bytes", picked.bytes)
    return None


def _write_picked_bytes(path, data: bytes):
    """Make sure the bytes the picker was given actually land on disk.

    On desktop the picker writes src_bytes itself; on other platforms
    it may only return the path (possibly empty), so write when the
    file is missing or empty and the folder exists.
    """
    if not path:
        return
    try:
        target = Path(path)
        if target.parent.exists() and (
                not target.exists() or target.stat().st_size == 0):
            target.write_bytes(data)
    except Exception:  # noqa: BLE001 - best effort, snack already shown
        pass


def _serialisable_project(state: AppState) -> dict:
    data = copy.deepcopy(state.project)
    data["version"] = project.VERSION
    sprites = data.get("sprites") or []
    if sprites:
        active = data.get("active_sprite", 0)
        if 0 <= active < len(sprites):
            data["sprite"] = sprites[active]
    return data


async def on_save(e):
    state = STATE
    data = json.dumps(_serialisable_project(state), ensure_ascii=False,
                      indent=2).encode("utf-8")
    try:
        path = await _picker_save_file(
            state, title=state.t("save_title"), file_name="sample.pys",
            data=data, ext="pys")
    except _PickerUnavailable:
        await open_name_dialog(state, state.t("save_title"), "sample",
                               save_project_action)
        return
    if path:
        _write_picked_bytes(path, data)
        show_snack(state, state.t("saved_to") + str(path))


async def save_project_action(state: AppState, name: str):
    path = project.save_project(state.project, name)
    show_snack(state, state.t("saved_to") + str(path))


async def on_export(e):
    state = STATE
    data = state.generated_code().encode("utf-8")
    try:
        path = await _picker_save_file(
            state, title=state.t("export_title"), file_name="my_project.py",
            data=data, ext="py")
    except _PickerUnavailable:
        await open_name_dialog(state, state.t("export_title"), "my_project",
                               export_action)
        return
    if path:
        _write_picked_bytes(path, data)
        show_snack(state, state.t("exported_to") + str(path))


async def export_action(state: AppState, name: str):
    path = project.export_python(state.project, name)
    show_snack(state, state.t("exported_to") + str(path))


def _load_handler(name: str):
    async def handler(e):
        await load_one(name)
    return handler


async def _load_fallback_dialog(state: AppState):
    names = project.list_projects()
    dlg = ft.AlertDialog(
        title=ft.Text(state.t("load_title")),
        content=ft.Column(
            [ft.FilledButton(n, on_click=_load_handler(n))
             for n in names] or [ft.Text(state.t("no_projects"))],
            scroll=ft.ScrollMode.AUTO, height=300),
    )
    await open_dialog(state, dlg)


async def on_load(e):
    state = STATE
    try:
        picked = await _picker_pick_file(
            state, title=state.t("load_title"), ext="pys")
    except _PickerUnavailable:
        await _load_fallback_dialog(state)
        return
    if picked is None:
        return
    kind, value = picked
    if kind == "path":
        await load_one(value)
    else:
        try:
            data = json.loads(value.decode("utf-8"))
        except Exception:  # noqa: BLE001 - bad file, keep current project
            show_snack(state, state.t("no_projects"))
            return
        state.project = project.migrate_project(data)
        await _finish_load(state, state.project.get("sprite", {})
                           .get("name", "project"))


async def load_one(name: str):
    state = STATE
    state.project = project.load_project(name)
    await _finish_load(state, name)


async def _finish_load(state: AppState, name: str):
    state.lang = state.project.get("language", "fa")
    state.target = []
    state.runtimes = []
    state.sync_runtimes()
    await render(state.page, state)
    show_snack(state, state.t("loaded") + name)


async def open_name_dialog(state: AppState, title: str, default: str, action):
    name_field = ft.TextField(value=default, label=state.t("filename"))

    async def do_save(e):
        close_dialog(state)
        await action(state, name_field.value.strip() or default)

    dlg = ft.AlertDialog(
        title=ft.Text(title),
        content=name_field,
        actions=[ft.FilledButton(state.t("btn_save"), on_click=do_save)],
    )
    await open_dialog(state, dlg)


async def open_dialog(state: AppState, dlg: ft.AlertDialog):
    state._dialog = dlg
    try:
        state.page.show_dialog(dlg)
    except Exception:
        state.page.overlay.append(dlg)
        dlg.open = True
        state.page.update()


def close_dialog(state: AppState):
    dlg = getattr(state, "_dialog", None)
    if dlg is not None:
        dlg.open = False
        if state.page is not None:
            try:
                state.page.pop_dialog()
            except Exception:
                pass


# ------------------------------------------------------- windows-app export
WINDOWS_BUILD_BAT = """@echo off
REM Build the PyS Windows app (.exe).
REM Needs Python 3.10+ and the Flutter SDK on this PC
REM (https://docs.flutter.dev/get-started/install/windows).
python -m venv .venv
call .venv\\Scripts\\activate.bat
pip install -r requirements.txt
flet build windows --project PyS --product "PyS" --org dev.pys
echo.
echo Done. If the build worked, the EXE is in build\\windows\\x64\\runner\\Release\\
pause
"""

WINDOWS_README = """PyS — Windows app project / پروژه برنامه ویندوز PyS
=====================================================

ENGLISH
-------
This ZIP is a READY-TO-BUILD Windows app project, not a finished .exe.
Building the actual EXE needs the Flutter SDK on this PC and cannot
run inside the PyS app itself.

How to build (on a Windows PC):
  1. Install Python 3.10+ and the Flutter SDK
     (https://docs.flutter.dev/get-started/install/windows).
  2. Unzip this folder and double-click build.bat.
     It creates a venv, installs flet, and runs:
       flet build windows --project PyS --product "PyS" --org dev.pys
  3. The EXE appears in build\\windows\\x64\\runner\\Release\\

Files:
  main.py          — your PyS project (generated Python code)
  requirements.txt — flet==1.1.4
  build.bat        — one-click build script
  README.txt       — this file

فارسی
-----
این فایل ZIP یک پروژه آماده برای ساخت برنامه ویندوز است، نه یک فایل exe آماده.
ساختن فایل exe واقعی به Flutter SDK روی همان کامپیوتر نیاز دارد و داخل
خود برنامه PyS انجام نمی‌شود.

ساخت روی کامپیوتر ویندوزی:
  ۱. پایتون ۳٫۱۰ به بالا و Flutter SDK را نصب کنید.
  ۲. این پوشه را باز کنید و روی build.bat دابل‌کلیک کنید.
  ۳. فایل exe در پوشه build\\windows\\x64\\runner\\Release ساخته می‌شود.
"""


def build_windows_export_zip(state: AppState) -> bytes:
    """ZIP of a ready-to-build Windows app project for this project."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.py", state.generated_code())
        zf.writestr("requirements.txt", "flet==1.1.4\n")
        zf.writestr("build.bat", WINDOWS_BUILD_BAT)
        zf.writestr("README.txt", WINDOWS_README)
    return buf.getvalue()


async def export_windows_action(state: AppState, name: str):
    """Fallback when no FilePicker: write the ZIP into projects/."""
    if not name.endswith(".zip"):
        name += ".zip"
    path = project.projects_dir() / name
    path.write_bytes(build_windows_export_zip(state))
    show_snack(state, state.t("exported_to") + str(path))


async def on_export_windows(e):
    state = STATE
    title = "خروجی برنامه ویندوز" if state.lang == "fa" \
        else "Export Windows app"
    data = build_windows_export_zip(state)
    try:
        path = await _picker_save_file(
            state, title=title, file_name="PyS-windows-app.zip",
            data=data, ext="zip")
    except _PickerUnavailable:
        await open_name_dialog(state, title, "PyS-windows-app",
                               export_windows_action)
        return
    if path:
        _write_picked_bytes(path, data)
        show_snack(state, state.t("exported_to") + str(path))


async def on_libraries(e):
    state = STATE
    status = libs.get_status_all()
    rows = []
    log = ft.Text("", size=12)

    async def install_one(pip_name: str, btn, status_text):
        btn.disabled = True
        status_text.value = state.t("installing")
        state.page.update()

        def progress(line):
            log.value = line[-120:]

        ok = await asyncio.to_thread(libs.install, pip_name, progress)
        status_text.value = (state.t("installed_short") if ok
                             else state.t("install_failed"))
        btn.disabled = not ok
        state.page.update()
        show_snack(state, state.t("install_done") if ok
                   else state.t("install_failed"))

    for item in status:
        status_text = ft.Text(
            state.t("installed_short") if item["installed"]
            else state.t("not_installed_short"),
            size=12,
            color="green" if item["installed"] else "red")
        btn = ft.FilledButton(
            state.t("btn_install"),
            disabled=item["installed"])

        def _install_handler(pip=item["pip"], b=btn, s=status_text):
            async def handler(ev):
                await install_one(pip, b, s)
            return handler

        btn.on_click = _install_handler()
        rows.append(ft.Row([
            ft.Text(item["name"], size=13, expand=True),
            ft.Text(item["category"], size=11, color="grey"),
            ft.Text("📦" if item["bundled"] else "☁️", size=12),
            status_text, btn,
        ]))
    dlg = ft.AlertDialog(
        title=ft.Text(state.t("library_title")),
        content=ft.Column([
            ft.Text(state.t("library_note"), size=12),
            log,
            ft.Column(rows, scroll=ft.ScrollMode.AUTO, height=420),
        ], scroll=ft.ScrollMode.AUTO),
    )
    await open_dialog(state, dlg)


# ------------------------------------------- sprite / scene / costume panels
def _select_sprite_handler(idx):
    async def handler(e):
        select_sprite(STATE, idx)
        await render(STATE.page, STATE)
    return handler


async def _on_add_sprite(e):
    add_sprite(STATE)
    await render(STATE.page, STATE)


async def _on_duplicate_sprite(e):
    duplicate_sprite(STATE, STATE.project.get("active_sprite", 0))
    await render(STATE.page, STATE)


async def _on_delete_sprite(e):
    if delete_sprite(STATE, STATE.project.get("active_sprite", 0)):
        await render(STATE.page, STATE)


def _select_costume_handler(idx):
    async def handler(e):
        select_costume(STATE, idx)
        await render(STATE.page, STATE)
    return handler


def _add_costume_handler(emoji, color):
    async def handler(e):
        add_costume_from_preset(STATE, emoji, color)
        await render(STATE.page, STATE)
    return handler


def _scene_select_handler():
    async def handler(e):
        try:
            STATE.project["active_scene"] = int(e.control.value)
        except (TypeError, ValueError):
            pass
        await render(STATE.page, STATE)
    return handler


async def on_add_scene(e):
    state = STATE
    chosen = {"color": SCENE_COLORS[1]}
    default_name = f"Scene {len(state.project['scenes']) + 1}"
    name_field = ft.TextField(
        value=default_name,
        label="نام صحنه" if state.lang == "fa" else "Scene name")
    preview = ft.Text(chosen["color"], size=12)

    def _swatch(color):
        def handler(ev):
            chosen["color"] = color
            preview.value = color
            if state.page is not None:
                state.page.update()
        return handler

    swatches = ft.Row([
        ft.Container(width=36, height=36, bgcolor=c, border_radius=6,
                     border=ft.Border.all(1, "#888888"),
                     on_click=_swatch(c))
        for c in SCENE_COLORS
    ], wrap=True)

    async def do_add(ev):
        close_dialog(state)
        add_scene(state, name_field.value.strip() or default_name,
                  chosen["color"])
        await render(state.page, state)

    dlg = ft.AlertDialog(
        title=ft.Text("صحنه جدید" if state.lang == "fa" else "New scene"),
        content=ft.Column([
            name_field,
            ft.Text("رنگ صحنه" if state.lang == "fa" else "Scene colour",
                    size=12),
            swatches,
            preview,
        ]),
        actions=[ft.FilledButton(state.t("btn_save"), on_click=do_add)],
    )
    await open_dialog(state, dlg)


def build_sprite_panel(state: AppState):
    sprites = state.project.get("sprites", [])
    active = state.project.get("active_sprite", 0)
    chips = []
    for i, spr in enumerate(sprites):
        rt = state.runtimes[i] if i < len(state.runtimes) else None
        emoji, _color = _costume_display(rt) if rt is not None \
            else ("🐱", "#FFA500")
        chips.append(ft.FilledButton(
            f"{emoji} {spr.get('name', 'Sprite')}",
            bgcolor="#4C97FF" if i == active else "#E0E0E0",
            color="white" if i == active else "black",
            on_click=_select_sprite_handler(i)))
    label = "اسپرایت‌ها" if state.lang == "fa" else "Sprites"
    return ft.Column([
        ft.Text(label, size=14, weight="bold"),
        ft.Row([
            *chips,
            ft.TextButton("＋", tooltip="＋" if state.lang != "fa"
                          else "اسپرایت جدید",
                          on_click=_on_add_sprite),
            ft.TextButton("⧉", tooltip="Duplicate" if state.lang != "fa"
                          else "تکثیر",
                          on_click=_on_duplicate_sprite),
            ft.TextButton("✕", tooltip="Delete" if state.lang != "fa"
                          else "حذف",
                          on_click=_on_delete_sprite),
        ], wrap=True),
    ], spacing=2)


def build_scene_row(state: AppState):
    scenes = state.project.get("scenes", [])
    active = state.project.get("active_scene", 0)
    label = "صحنه" if state.lang == "fa" else "Scene"
    dropdown = ft.Dropdown(
        value=str(active),
        options=[ft.dropdown.Option(str(i), s.get("name", f"Scene {i + 1}"))
                 for i, s in enumerate(scenes)],
        width=170, text_size=13,
        on_select=_scene_select_handler())
    return ft.Row([
        ft.Text(label, size=13, weight="bold"),
        dropdown,
        ft.FilledButton("＋ " + label, on_click=on_add_scene),
    ], wrap=True)


def build_costume_row(state: AppState):
    sprite = state.active_sprite_dict()
    costumes = sprite.get("costumes") or []
    current = sprite.get("costume", 0)
    label = "لباس‌ها" if state.lang == "fa" else "Costumes"
    chips = []
    for i, costume in enumerate(costumes):
        chips.append(ft.FilledButton(
            f"{costume.get('emoji', '🐱')} {costume.get('name', '')}",
            bgcolor="#9966FF" if i == current else "#E0E0E0",
            color="white" if i == current else "black",
            on_click=_select_costume_handler(i)))
    add_label = "افزودن:" if state.lang == "fa" else "Add:"
    presets = [ft.TextButton(emoji, on_click=_add_costume_handler(emoji, color))
               for emoji, color in COSTUME_PRESETS]
    return ft.Column([
        ft.Text(label, size=13, weight="bold"),
        ft.Row([*chips], wrap=True),
        ft.Row([ft.Text(add_label, size=12), *presets], wrap=True),
    ], spacing=2)


def _add_handler(block_id: str):
    async def handler(e):
        await on_add_block(block_id)
    return handler


def build_palette(state: AppState):
    sections = []
    for cat_id, color in blocks_mod.CATEGORIES:
        cat_label = state.t("cat_" + cat_id)
        buttons = []
        for b in blocks_mod.blocks_by_category(cat_id):
            label = i18n.block_label(
                state.lang, b.label_key,
                {p.name: p.default for p in b.params})
            button = ft.FilledButton(
                label, bgcolor=color, color="white",
                on_click=_add_handler(b.id),
            )
            # draggable: drop the button on the workspace to add the block
            buttons.append(ft.Draggable(
                group="pys-blocks",
                data=b.id,
                content=button,
                content_feedback=ft.Container(
                    content=ft.Text(label, size=13, color="white",
                                    weight="bold"),
                    bgcolor=color, padding=8, border_radius=8,
                    opacity=0.85),
            ))
        sections.append(ft.Text(cat_label, size=14, weight="bold", color=color))
        sections.extend(buttons)
    return ft.Column(sections, scroll=ft.ScrollMode.AUTO, spacing=4)


def build_stage(state: AppState):
    state.sync_runtimes()
    dots = []
    for rt in state.runtimes:
        left, top, d = sprite_left_top_for(rt)
        emoji, color = _costume_display(rt)
        dots.append(ft.Container(
            width=d, height=d, left=left, top=top,
            bgcolor=color, border_radius=d // 2,
            content=ft.Text(emoji, size=22),
            alignment=ft.Alignment(0, 0),
            visible=rt.visible))
    state.sprite_dots = dots
    active = state.project.get("active_sprite", 0)
    state.sprite_dot = dots[active] if 0 <= active < len(dots) else None
    rt = state.runtime
    left, top, d = sprite_left_top_for(rt)
    state.say_bubble = ft.Text(
        "", size=13, left=left + d + 4, top=max(4, top - 8),
        bgcolor="white", visible=False)
    state.stage_box = ft.Container(
        width=STAGE_W, height=STAGE_H,
        bgcolor=state.active_scene().get("color", "#FFFFFF"),
        border=ft.Border.all(2, "#4C97FF"), border_radius=8,
        content=ft.Stack([*dots, state.say_bubble]))
    return state.stage_box


async def render(page: ft.Page, state: AppState):
    state.page = page
    state.sync_runtimes()
    page.title = state.t("app_title")
    page.rtl = i18n.is_rtl(state.lang)
    page.scroll = ft.ScrollMode.AUTO

    # System file picker (added once to the overlay; falls back to the
    # projects-folder dialogs when unavailable, e.g. headless tests).
    if state.file_picker is None:
        try:
            state.file_picker = ft.FilePicker()
        except Exception:  # noqa: BLE001 - picker optional
            state.file_picker = None
    if state.file_picker is not None:
        try:
            if not any(c is state.file_picker for c in page.overlay):
                page.overlay.append(state.file_picker)
        except Exception:  # noqa: BLE001 - overlay is a plain list in tests
            pass

    lang_dropdown = ft.Dropdown(
        value=state.lang,
        options=[ft.dropdown.Option(code, name)
                 for code, name in i18n.LANGUAGES],
        width=170, text_size=13,
        on_select=on_language_change)

    win_label = "خروجی برنامه ویندوز" if state.lang == "fa" \
        else "Export Windows app"
    topbar = ft.Row([
        ft.Text("🐱 PyS", size=20, weight="bold"),
        ft.Text(state.t("app_title"), size=13, expand=True),
        lang_dropdown,
        ft.FilledButton(state.t("btn_run"), bgcolor="#59C059",
                          color="white", on_click=on_run),
        ft.FilledButton(state.t("btn_stop"), bgcolor="#D32F2F",
                          color="white", on_click=on_stop),
        ft.FilledButton(state.t("btn_clear"), on_click=on_clear),
        ft.FilledButton(state.t("btn_export"), on_click=on_export),
        ft.FilledButton(win_label, on_click=on_export_windows),
        ft.FilledButton(state.t("btn_save"), on_click=on_save),
        ft.FilledButton(state.t("btn_load"), on_click=on_load),
        ft.FilledButton(state.t("btn_library"), on_click=on_libraries),
    ], wrap=True)

    palette = ft.Container(
        content=ft.Column([
            ft.Text(state.t("palette_title"), size=15, weight="bold"),
            build_palette(state),
        ], scroll=ft.ScrollMode.AUTO),
        width=270, padding=8,
        bgcolor="#F5F5F5", border_radius=8)

    target_row = ft.Row([
        ft.Text(state.t("workspace_title"), size=15, weight="bold", expand=True),
        ft.Text(state.t("target") + state.target_name(), size=12),
        ft.FilledButton(state.t("btn_add_root"),
                          on_click=_target_handler([]))
        if state.target else ft.Text(""),
    ])
    workspace = ft.Container(
        content=ft.Column([
            target_row,
            *build_workspace_rows(state, state.target_list(), [], page),
            _end_drop_zone(state),
        ], scroll=ft.ScrollMode.AUTO, spacing=6),
        padding=8, expand=True,
        bgcolor="#FFFFFF", border=ft.Border.all(1, "#DDDDDD"),
        border_radius=8)

    state.code_field = ft.TextField(
        value=state.generated_code(), multiline=True, read_only=True,
        min_lines=14, expand=True, text_size=12)
    state.pos_label = ft.Text("", size=12)
    right = ft.Column([
        ft.Text(state.t("stage_title"), size=15, weight="bold"),
        build_sprite_panel(state),
        build_scene_row(state),
        build_costume_row(state),
        build_stage(state),
        state.pos_label,
        ft.Text(state.t("code_title"), size=15, weight="bold"),
        state.code_field,
    ], width=500, spacing=6)

    page.clean()
    page.add(topbar, ft.Row([palette, workspace, right],
                            vertical_alignment=ft.CrossAxisAlignment.START,
                            expand=True))
    page.update()


def error_log_path() -> Path:
    """Where a startup failure is logged (next to the exe when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "pys-error.log"
    return Path.cwd() / "pys-error.log"


def write_error_log(exc: BaseException) -> Path:
    """Write a readable startup-failure log; returns its path."""
    path = error_log_path()
    text = (
        "PyS failed to start\n"
        f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Error: {type(exc).__name__}: {exc}\n\n"
        + "".join(traceback.format_exception(exc))
    )
    try:
        path.write_text(text, encoding="utf-8")
    except Exception:
        pass
    return path


async def main(page: ft.Page):
    try:
        await render(page, STATE)
    except Exception as exc:  # noqa: BLE001 - show the user, don't die silent
        path = write_error_log(exc)
        try:
            page.clean()
            page.add(
                ft.Text("PyS — خطا در راه‌اندازی", size=18, weight="bold"),
                ft.Text(
                    "برنامه باز نشد. جزئیات خطا در این فایل نوشته شد:\n"
                    f"{path}", size=13),
                ft.Text(str(exc), size=12),
            )
            page.update()
        except Exception:
            pass


if __name__ == "__main__":
    try:
        ft.run(main)
    except Exception as exc:  # noqa: BLE001 - log it, then exit nonzero
        write_error_log(exc)
        raise

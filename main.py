"""PyS v0.1 — Scratch-like block editor with Python output (Flet app).

One codebase builds BOTH:
    flet build windows   -> PyS.exe
    flet build apk       -> PyS.apk
Run locally:  .venv/bin/python main.py   (or:  flet run)
Default language: Persian (fa).
"""
from __future__ import annotations

import asyncio
import math
import os
import random
import sys
import time
from pathlib import Path

import flet as ft

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pys.core import blocks as blocks_mod  # noqa: E402
from pys.core import codegen, i18n, libs, project  # noqa: E402

STAGE_W, STAGE_H = 480, 360


# ------------------------------------------------------------------ runtime
class RuntimeSprite:
    """Live sprite state for the in-app stage preview."""

    def __init__(self, sprite: dict | None = None):
        sprite = sprite or {}
        self.name = sprite.get("name", "Cat")
        self.x = float(sprite.get("x", 0))
        self.y = float(sprite.get("y", 0))
        self.direction = float(sprite.get("direction", 90))
        self.size = float(sprite.get("size", 100))
        self.visible = True
        self.costume = 0
        self.say_text = ""
        self.volume = 100
        self.vars: dict = {}
        self.stopped = False

    def reset(self, sprite: dict | None = None):
        self.__init__(sprite)


def _safe_eval(expr: str, sprite: RuntimeSprite):
    """Evaluate a tiny expression (numbers, vars, x/y, comparisons)."""
    namespace = {"x": sprite.x, "y": sprite.y, "direction": sprite.direction,
                 "size": sprite.size, **sprite.vars}
    return eval(expr, {"__builtins__": {}}, namespace)  # noqa: S307


async def execute_blocks(instances: list, sprite: RuntimeSprite,
                         emit=None, max_forever: int = 100):
    """Interpret block instances against the live sprite.

    emit() is an async callback called after every visible action so the
    UI can redraw the stage. `forever` is capped at max_forever rounds
    inside the app (the exported .py has a real infinite loop).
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
            sprite.costume = (sprite.costume + 1) % 2
            await _emit()
        elif block_id == "play_sound":
            print(f"[PyS sound] {p.get('sound', 'Meow')}")
        elif block_id == "set_volume":
            sprite.volume = float(p.get("volume", 100))
        elif block_id == "stop_sounds":
            pass
        elif block_id == "wait":
            await asyncio.sleep(float(p.get("secs", 1)))
        elif block_id == "repeat":
            for _ in range(int(float(p.get("times", 4)))):
                await execute_blocks(children, sprite, emit, max_forever)
                if sprite.stopped:
                    return
        elif block_id == "forever":
            for _ in range(max_forever):
                await execute_blocks(children, sprite, emit, max_forever)
                if sprite.stopped:
                    return
        elif block_id in ("if", "if_else"):
            try:
                cond = bool(_safe_eval(str(p.get("condition", "True")), sprite))
            except Exception:
                cond = False
            if cond:
                await execute_blocks(children, sprite, emit, max_forever)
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


# ------------------------------------------------------------------- state
class AppState:
    def __init__(self):
        self.project = project.default_project("fa")
        self.lang = "fa"
        self.target: list = []  # path of indices into nested blocks; [] = root
        self.runtime = RuntimeSprite(self.project["sprite"])
        self.running = False
        # UI refs (filled by render)
        self.page: ft.Page | None = None
        self.code_field: ft.TextField | None = None
        self.sprite_dot: ft.Container | None = None
        self.say_bubble: ft.Text | None = None
        self.stage_box: ft.Container | None = None
        self.pos_label: ft.Text | None = None

    def t(self, key: str) -> str:
        return i18n.get_string(self.lang, key)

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
        return codegen.generate_code(
            self.project["blocks"], self.project.get("sprite"),
            filename="my_project.py")


STATE = AppState()


# ------------------------------------------------------------- stage helpers
def sprite_left_top(state: AppState):
    size = max(10, state.runtime.size)
    d = max(24, int(40 * size / 100))
    left = STAGE_W // 2 + int(state.runtime.x) - d // 2
    top = STAGE_H // 2 - int(state.runtime.y) - d // 2
    return left, top, d


async def refresh_stage(state: AppState):
    if state.sprite_dot is None or state.page is None:
        return
    left, top, d = sprite_left_top(state)
    state.sprite_dot.left = left
    state.sprite_dot.top = top
    state.sprite_dot.width = d
    state.sprite_dot.height = d
    state.sprite_dot.bgcolor = "#FFA500" if state.runtime.costume == 0 else "#4C97FF"
    state.sprite_dot.visible = state.runtime.visible
    if state.say_bubble is not None:
        state.say_bubble.value = state.runtime.say_text
        state.say_bubble.visible = bool(state.runtime.say_text)
        state.say_bubble.left = min(left + d + 4, STAGE_W - 120)
        state.say_bubble.top = max(4, top - 8)
    if state.pos_label is not None:
        state.pos_label.value = (
            f"x: {state.runtime.x:.0f}   y: {state.runtime.y:.0f}   "
            f"direction: {state.runtime.direction:.0f}°   "
            f"size: {state.runtime.size:.0f}%")
    state.page.update()


def refresh_code(state: AppState):
    if state.code_field is not None:
        state.code_field.value = state.generated_code()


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
        rows.append(row)
        if inst.get("children"):
            child_rows = build_workspace_rows(state, inst["children"], here, page)
            rows.append(ft.Container(content=ft.Column(child_rows, spacing=4),
                                     margin=ft.Margin.only(left=24)))
    return rows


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
    state.runtime.reset(state.project["sprite"])
    state.runtime.stopped = False
    await refresh_stage(state)

    async def emit():
        await refresh_stage(state)

    await execute_blocks(state.project["blocks"], state.runtime, emit)
    state.runtime.say_text = ""
    await refresh_stage(state)
    state.running = False
    show_snack(state, state.t("run_done"))


async def on_stop(e):
    """Stop a running script (sets the flag the interpreter checks)."""
    STATE.runtime.stopped = True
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


async def on_save(e):
    state = STATE
    await open_name_dialog(state, state.t("save_title"), "sample",
                           save_project_action)


async def save_project_action(state: AppState, name: str):
    path = project.save_project(state.project, name)
    show_snack(state, state.t("saved_to") + str(path))


async def on_export(e):
    state = STATE
    await open_name_dialog(state, state.t("export_title"), "my_project",
                           export_action)


async def export_action(state: AppState, name: str):
    path = project.export_python(state.project, name)
    show_snack(state, state.t("exported_to") + str(path))


def _load_handler(name: str):
    async def handler(e):
        await load_one(name)
    return handler


async def on_load(e):
    state = STATE
    names = project.list_projects()
    dlg = ft.AlertDialog(
        title=ft.Text(state.t("load_title")),
        content=ft.Column(
            [ft.FilledButton(n, on_click=_load_handler(n))
             for n in names] or [ft.Text(state.t("no_projects"))],
            scroll=ft.ScrollMode.AUTO, height=300),
    )
    await open_dialog(state, dlg)


async def load_one(name: str):
    state = STATE
    state.project = project.load_project(name)
    state.lang = state.project.get("language", "fa")
    state.target = []
    state.runtime.reset(state.project.get("sprite"))
    close_dialog(state)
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


def _add_handler(block_id: str):
    async def handler(e):
        await on_add_block(block_id)
    return handler


def build_palette(state: AppState):
    sections = []
    for cat_id, color in blocks_mod.CATEGORIES:
        cat_label = state.t("cat_" + cat_id)
        buttons = [
            ft.FilledButton(
                i18n.block_label(state.lang, b.label_key,
                                 {p.name: p.default for p in b.params}),
                bgcolor=color, color="white",
                on_click=_add_handler(b.id),
            )
            for b in blocks_mod.blocks_by_category(cat_id)
        ]
        sections.append(ft.Text(cat_label, size=14, weight="bold", color=color))
        sections.extend(buttons)
    return ft.Column(sections, scroll=ft.ScrollMode.AUTO, spacing=4)


def build_stage(state: AppState):
    left, top, d = sprite_left_top(state)
    state.sprite_dot = ft.Container(
        width=d, height=d, left=left, top=top,
        bgcolor="#FFA500", border_radius=d // 2,
        content=ft.Text("🐱", size=22),
        alignment=ft.Alignment(0, 0),
        visible=state.runtime.visible)
    state.say_bubble = ft.Text(
        "", size=13, left=left + d + 4, top=max(4, top - 8),
        bgcolor="white", visible=False)
    state.stage_box = ft.Container(
        width=STAGE_W, height=STAGE_H, bgcolor="white",
        border=ft.Border.all(2, "#4C97FF"), border_radius=8,
        content=ft.Stack([state.sprite_dot, state.say_bubble]))
    return state.stage_box


async def render(page: ft.Page, state: AppState):
    state.page = page
    page.title = state.t("app_title")
    page.rtl = i18n.is_rtl(state.lang)
    page.scroll = ft.ScrollMode.AUTO

    lang_dropdown = ft.Dropdown(
        value=state.lang,
        options=[ft.dropdown.Option(code, name)
                 for code, name in i18n.LANGUAGES],
        width=170, text_size=13,
        on_select=on_language_change)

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


async def main(page: ft.Page):
    await render(page, STATE)


if __name__ == "__main__":
    ft.run(main)

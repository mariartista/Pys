"""PyS core — project save/load (.pys JSON) and .py export."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path

from .codegen import generate_code

VERSION = "1.0.0"

DEFAULT_COSTUMES = [
    {"name": "costume1", "emoji": "🐱", "color": "#FFA500"},
    {"name": "costume2", "emoji": "😺", "color": "#4C97FF"},
]

DEFAULT_SCENES = [
    {"name": "Scene 1", "color": "#FFFFFF"},
]


def _default_sprite(name: str = "Cat") -> dict:
    return {"name": name, "x": 0, "y": 0, "direction": 90, "size": 100,
            "costume": 0, "costumes": copy.deepcopy(DEFAULT_COSTUMES)}


def default_project(language: str = "fa") -> dict:
    sprite = _default_sprite()
    return {
        "app": "PyS",
        "version": VERSION,
        "language": language,
        # v1.0 format: several sprites + scenes. "sprite" is kept as the
        # active sprite dict for backward compatibility with v0.1 files.
        "sprite": copy.deepcopy(sprite),
        "sprites": [sprite],
        "active_sprite": 0,
        "scenes": copy.deepcopy(DEFAULT_SCENES),
        "active_scene": 0,
        "blocks": [],
    }


def migrate_project(data: dict) -> dict:
    """Bring any loaded project dict up to the v1.0 format.

    Old v0.1 files have only a legacy "sprite" dict (no "sprites" key);
    they gain the sprites/scenes lists built from that sprite.
    """
    project = default_project(data.get("language", "fa"))
    had_sprites = isinstance(data.get("sprites"), list) \
        and bool(data["sprites"])
    project.update(data)
    # --- sprites ---
    sprites = project.get("sprites")
    if not had_sprites or not isinstance(sprites, list) or not sprites:
        legacy = project.get("sprite") or {}
        sprite = _default_sprite(legacy.get("name", "Cat"))
        for key in ("x", "y", "direction", "size"):
            if key in legacy:
                sprite[key] = legacy[key]
        if isinstance(legacy.get("costumes"), list) and legacy["costumes"]:
            sprite["costumes"] = legacy["costumes"]
        if isinstance(legacy.get("costume"), int):
            sprite["costume"] = legacy["costume"]
        sprites = [sprite]
        project["sprites"] = sprites
    for sprite in sprites:
        if not isinstance(sprite.get("costumes"), list) \
                or not sprite["costumes"]:
            sprite["costumes"] = copy.deepcopy(DEFAULT_COSTUMES)
        sprite.setdefault("costume", 0)
        for key, default in (("x", 0), ("y", 0), ("direction", 90),
                             ("size", 100)):
            sprite.setdefault(key, default)
    active = project.get("active_sprite", 0)
    if not isinstance(active, int) or not 0 <= active < len(sprites):
        active = 0
    project["active_sprite"] = active
    # keep the legacy "sprite" key in sync with the active sprite
    project["sprite"] = sprites[active]
    # --- scenes ---
    scenes = project.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        scenes = copy.deepcopy(DEFAULT_SCENES)
        project["scenes"] = scenes
    for scene in scenes:
        scene.setdefault("name", "Scene")
        scene.setdefault("color", "#FFFFFF")
    active_scene = project.get("active_scene", 0)
    if not isinstance(active_scene, int) \
            or not 0 <= active_scene < len(scenes):
        active_scene = 0
    project["active_scene"] = active_scene
    return project


def projects_dir(base: str | os.PathLike | None = None) -> Path:
    """Folder for saved projects (next to the app, or ~/.pys)."""
    if base is not None:
        path = Path(base)
    else:
        here = Path(__file__).resolve().parent.parent.parent
        path = here / "projects"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_project(project: dict, filename: str,
                  base: str | os.PathLike | None = None) -> Path:
    if not filename.endswith(".pys"):
        filename += ".pys"
    path = projects_dir(base) / filename
    project = dict(project)
    project["version"] = VERSION
    # keep the legacy "sprite" key in sync with the active sprite
    sprites = project.get("sprites") or []
    if sprites:
        active = project.get("active_sprite", 0)
        if 0 <= active < len(sprites):
            project["sprite"] = sprites[active]
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return path


def load_project(filename: str,
                  base: str | os.PathLike | None = None) -> dict:
    path = projects_dir(base) / filename
    if not path.exists() and Path(filename).exists():
        path = Path(filename)
    data = json.loads(path.read_text(encoding="utf-8"))
    return migrate_project(data)


def list_projects(base: str | os.PathLike | None = None) -> list[str]:
    folder = projects_dir(base)
    return sorted(p.name for p in folder.glob("*.pys"))


def export_python(project: dict, filename: str,
                  base: str | os.PathLike | None = None) -> Path:
    if not filename.endswith(".py"):
        filename += ".py"
    path = projects_dir(base) / filename
    code = generate_code(project.get("blocks", []),
                         project.get("sprite"), filename=filename,
                         sprites=project.get("sprites"),
                         scene=_active_scene(project),
                         active_sprite=project.get("active_sprite", 0))
    path.write_text(code, encoding="utf-8")
    return path


def _active_scene(project: dict) -> dict:
    scenes = project.get("scenes") or copy.deepcopy(DEFAULT_SCENES)
    active = project.get("active_scene", 0)
    if not isinstance(active, int) or not 0 <= active < len(scenes):
        active = 0
    return scenes[active]

"""PyS core — project save/load (.pys JSON) and .py export."""
from __future__ import annotations

import json
import os
from pathlib import Path

from .codegen import generate_code

VERSION = "0.1.0"


def default_project(language: str = "fa") -> dict:
    return {
        "app": "PyS",
        "version": VERSION,
        "language": language,
        "sprite": {"name": "Cat", "x": 0, "y": 0, "direction": 90,
                   "size": 100},
        "blocks": [],
    }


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
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return path


def load_project(filename: str,
                  base: str | os.PathLike | None = None) -> dict:
    path = projects_dir(base) / filename
    if not path.exists() and Path(filename).exists():
        path = Path(filename)
    data = json.loads(path.read_text(encoding="utf-8"))
    project = default_project(data.get("language", "fa"))
    project.update(data)
    return project


def list_projects(base: str | os.PathLike | None = None) -> list[str]:
    folder = projects_dir(base)
    return sorted(p.name for p in folder.glob("*.pys"))


def export_python(project: dict, filename: str,
                  base: str | os.PathLike | None = None) -> Path:
    if not filename.endswith(".py"):
        filename += ".py"
    path = projects_dir(base) / filename
    code = generate_code(project.get("blocks", []),
                         project.get("sprite"), filename=filename)
    path.write_text(code, encoding="utf-8")
    return path

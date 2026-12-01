"""Tests for PyS v0.1 core: blocks, codegen, i18n, libs, project."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pys.core import blocks, codegen, i18n, libs, project  # noqa: E402


def sample_blocks():
    """A Scratch-like script: move, repeat, say."""
    return [
        {"def": "when_flag", "params": {}, "children": []},
        {"def": "move", "params": {"steps": 10}, "children": []},
        {"def": "say", "params": {"text": "سلام!"}, "children": []},
        {"def": "repeat", "params": {"times": 4}, "children": [
            {"def": "move", "params": {"steps": 10}, "children": []},
            {"def": "turn_right", "params": {"degrees": 90}, "children": []},
        ]},
        {"def": "set_var", "params": {"var": "امتیاز", "value": "0"},
         "children": []},
        {"def": "change_var", "params": {"var": "امتیاز", "amount": 1},
         "children": []},
    ]


def test_block_count():
    assert len(blocks.BLOCKS) >= 25, len(blocks.BLOCKS)
    cats = {b.category for b in blocks.BLOCKS}
    assert len(cats) == 10, cats
    print(f"OK blocks: {len(blocks.BLOCKS)} blocks in {len(cats)} categories")


def test_i18n_32():
    assert len(i18n.LANGUAGES) == 32, len(i18n.LANGUAGES)
    for code, _name in i18n.LANGUAGES:
        assert i18n.get_string(code, "btn_run"), code
        assert i18n.get_string(code, "cat_motion"), code
    assert i18n.block_label("fa", "move", {"steps": 10}) == "حرکت کن 10 قدم"
    assert i18n.get_string("fa", "btn_run").startswith("▶")
    assert i18n.is_rtl("fa") and i18n.is_rtl("ar") and not i18n.is_rtl("en")
    print("OK i18n: 32 languages, fa/en full, 30 partial")


def test_libs_38():
    assert len(libs.LIBRARIES) == 38, len(libs.LIBRARIES)
    names = [lib[1] for lib in libs.LIBRARIES]
    assert "pygame" in names and len(set(names)) == 38
    status = libs.get_status_all()
    assert len(status) == 38
    assert libs.is_installed("pygame") is True
    print("OK libs: 38 libraries, pygame installed:",
          sum(1 for s in status if s["installed"]), "installed total")


def test_codegen_compiles_and_runs():
    code = codegen.generate_code(sample_blocks(), filename="sample.py")
    assert "for _ in range(4):" in code
    assert "sprite.move(10)" in code
    assert "sprite.say('سلام!')" in code
    assert "def main():" in code
    assert "HAS_PYGAME" in code
    compile(code, "sample.py", "exec")  # syntax check
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.py"
        path.write_text(code, encoding="utf-8")
        env = dict(os.environ, SDL_VIDEODRIVER="dummy",
                   PYS_DEMO_SECONDS="2", PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(path)], capture_output=True, text=True,
            encoding="utf-8", env=env, timeout=60)
        assert proc.returncode == 0, proc.stderr[-2000:]
        assert "move 10" in proc.stdout
        assert "سلام!" in proc.stdout
    print("OK codegen: sample compiles + runs headless (pygame dummy video)")


def test_project_roundtrip():
    proj = project.default_project("fa")
    proj["blocks"] = sample_blocks()
    with tempfile.TemporaryDirectory() as tmp:
        saved = project.save_project(proj, "test1", base=tmp)
        assert saved.exists()
        loaded = project.load_project("test1.pys", base=tmp)
        assert loaded["blocks"] == sample_blocks()
        assert loaded["language"] == "fa"
        exported = project.export_python(loaded, "test1", base=tmp)
        assert exported.exists()
        compile(exported.read_text(encoding="utf-8"), "test1.py", "exec")
        assert project.list_projects(base=tmp) == ["test1.pys"]
    print("OK project: save/load/export round-trip")


if __name__ == "__main__":
    test_block_count()
    test_i18n_32()
    test_libs_38()
    test_codegen_compiles_and_runs()
    test_project_roundtrip()
    print("ALL CORE TESTS PASSED")

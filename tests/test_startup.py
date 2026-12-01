"""Tests for the PyS startup safety net.

A Python-side failure at startup must write a readable pys-error.log
(next to the exe when frozen, else in the working directory) and show an
error on the page instead of a silent blank window.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as app  # noqa: E402
from tests.test_render import FakePage  # noqa: E402


def test_write_error_log():
    with tempfile.TemporaryDirectory() as tmp:
        old = os.getcwd()
        os.chdir(tmp)
        try:
            try:
                raise RuntimeError("boom-startup")
            except RuntimeError as exc:
                path = app.write_error_log(exc)
            assert path.name == "pys-error.log"
            text = path.read_text(encoding="utf-8")
            assert "RuntimeError: boom-startup" in text
            assert "Traceback" in text
            print("OK startup: error log written with exception + traceback")
        finally:
            os.chdir(old)


def test_main_shows_error_when_render_fails():
    async def run():
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                real_render = app.render

                async def boom(page, state):
                    raise ValueError("render exploded")

                app.render = boom
                try:
                    page = FakePage()
                    await app.main(page)
                finally:
                    app.render = real_render
                log = Path(tmp) / "pys-error.log"
                assert log.is_file(), "main() must write pys-error.log"
                assert "ValueError: render exploded" in log.read_text(
                    encoding="utf-8")
                shown = " ".join(
                    str(getattr(c, "value", "")) for c in page.added)
                assert "خطا" in shown, shown
                assert "pys-error.log" in shown, shown
                print("OK startup: failed render -> log file + error on page")
            finally:
                os.chdir(old)

    asyncio.run(run())


if __name__ == "__main__":
    test_write_error_log()
    test_main_shows_error_when_render_fails()
    print("ALL STARTUP TESTS PASSED")

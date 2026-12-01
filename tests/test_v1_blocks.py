"""Tests for PyS v1.0 core blocks: if_else else-branch, sensing, lists,
functions — interpreter behaviour AND generated-code behaviour."""
import asyncio
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as app  # noqa: E402
from pys.core import blocks, codegen  # noqa: E402

NEW_IDS = ["touching_edge", "touching_sprite", "ask", "reset_timer",
           "list_add", "list_remove", "list_clear", "list_length",
           "define_function", "call_function"]


def _run(instances, sprite=None):
    sprite = sprite or app.RuntimeSprite()
    asyncio.run(app.execute_blocks(instances, sprite))
    return sprite


def _say(text):
    return {"def": "say", "params": {"text": text}, "children": []}


def test_new_blocks_registered():
    assert len(blocks.BLOCKS) == 42, len(blocks.BLOCKS)
    cats = {c for c, _ in blocks.CATEGORIES}
    assert cats == {"event", "motion", "looks", "sound", "control",
                    "variables", "operators", "sensing", "lists",
                    "functions"}, cats
    for block_id in NEW_IDS:
        assert block_id in blocks.BY_ID, block_id
    inst = blocks.new_instance("if_else")
    assert inst["else_children"] == [], inst
    assert blocks.BY_ID["touching_edge"].container is True
    assert blocks.BY_ID["define_function"].container is True
    assert blocks.BY_ID["touching_sprite"].params[0].default == "Cat"
    assert blocks.BY_ID["ask"].params[0].default == "اسمت چیه؟"
    print("OK v1-blocks: 42 blocks, 10 categories, new ids + else_children")


def test_if_else_interpreter():
    true_branch = [{"def": "if_else",
                    "params": {"condition": "x == 0"},
                    "children": [_say("then")],
                    "else_children": [_say("else")]}]
    sprite = _run(true_branch)
    assert sprite.say_text == "then", sprite.say_text
    false_branch = [{"def": "if_else",
                     "params": {"condition": "x > 0"},
                     "children": [_say("then")],
                     "else_children": [_say("else")]}]
    sprite = _run(false_branch)
    assert sprite.say_text == "else", sprite.say_text
    # plain "if" still runs only children (no else)
    sprite = _run([{"def": "if", "params": {"condition": "x > 0"},
                    "children": [_say("then")]}])
    assert sprite.say_text == "", sprite.say_text
    # old v0.1 instance WITHOUT the else_children key keeps working
    sprite = _run([{"def": "if_else", "params": {"condition": "x > 0"},
                    "children": [_say("then")]}])
    assert sprite.say_text == "", sprite.say_text
    print("OK if_else: interpreter runs then/else; old instances w/o key OK")


def test_if_else_codegen():
    code = codegen.generate_code([
        {"def": "if_else", "params": {"condition": "x > 0"},
         "children": [_say("then")], "else_children": [_say("else")]}])
    assert "if sprite.x > 0:" in code  # bare x -> sprite.x (v1.0 fix)
    assert "else:" in code
    assert "pass  # else branch" not in code
    assert "sprite.say('else')" in code
    compile(code, "if_else.py", "exec")
    # empty else branch still compiles (renders pass)
    code2 = codegen.generate_code([
        {"def": "if_else", "params": {"condition": "x > 0"},
         "children": [_say("then")], "else_children": []}])
    assert "else:" in code2
    compile(code2, "if_else_empty.py", "exec")
    print("OK if_else codegen: real else branch emitted, compiles")


def test_count_blocks_else():
    assert codegen.count_blocks([
        {"def": "if_else", "params": {"condition": "True"},
         "children": [_say("a")], "else_children": [_say("b"), _say("c")]}]) == 4
    assert codegen.count_blocks([
        {"def": "if_else", "params": {"condition": "True"},
         "children": []}]) == 1  # missing else_children key: no crash
    print("OK count_blocks: else_children counted, missing key tolerated")


def test_touching_edge():
    sprite = app.RuntimeSprite({"x": 240, "y": 0})
    assert sprite.touching_edge() is True
    sprite = app.RuntimeSprite({"x": 0, "y": -180})
    assert sprite.touching_edge() is True
    sprite = app.RuntimeSprite({"x": 0, "y": 0})
    assert sprite.touching_edge() is False
    sprite = _run([{"def": "touching_edge", "params": {},
                    "children": [_say("edge")]}],
                  app.RuntimeSprite({"x": 239, "y": 0}))
    assert sprite.say_text == "", sprite.say_text
    sprite = _run([{"def": "touching_edge", "params": {},
                    "children": [_say("edge")]}],
                  app.RuntimeSprite({"x": 240, "y": 0}))
    assert sprite.say_text == "edge", sprite.say_text
    print("OK touching_edge: |x|>=240 or |y|>=180, interpreter gates children")


def test_touching_sprite():
    me = app.RuntimeSprite({"name": "Cat", "x": 0, "y": 0})
    other = app.RuntimeSprite({"name": "Dog", "x": 30, "y": 40})  # 50px away
    far = app.RuntimeSprite({"name": "Dog", "x": 200, "y": 0})
    assert me.touching_sprite("Dog") is False  # all_sprites empty
    me.all_sprites = [other]
    assert me.touching_sprite("Dog") is True
    assert me.touching_sprite("Bird") is False  # name not found
    me.all_sprites = [far]
    assert me.touching_sprite("Dog") is False  # too far
    sprite = _run([{"def": "touching_sprite", "params": {"other": "Dog"},
                    "children": [_say("near")]}],
                  me)
    assert sprite.say_text == "", sprite.say_text
    me.all_sprites = [other]
    sprite = _run([{"def": "touching_sprite", "params": {"other": "Dog"},
                    "children": [_say("near")]}], me)
    assert sprite.say_text == "near", sprite.say_text
    print("OK touching_sprite: 50px Euclidean, empty/missing/far = False")


def test_lists_interpreter():
    sprite = _run([
        {"def": "list_add", "params": {"list": "لیست", "value": "1"},
         "children": []},
        {"def": "list_add", "params": {"list": "لیست", "value": "1.5"},
         "children": []},
        {"def": "list_add", "params": {"list": "لیست", "value": "سلام"},
         "children": []},
    ])
    assert sprite.vars["لیست"] == [1, 1.5, "سلام"], sprite.vars
    sprite = _run([
        {"def": "list_add", "params": {"list": "لیست", "value": "10"},
         "children": []},
        {"def": "list_add", "params": {"list": "لیست", "value": "20"},
         "children": []},
        {"def": "list_remove", "params": {"list": "لیست", "index": 1},
         "children": []},
        {"def": "list_remove", "params": {"list": "لیست", "index": 99},
         "children": []},  # out of range: no-op, no crash
        {"def": "list_length", "params": {"list": "لیست", "var": "طول"},
         "children": []},
    ])
    assert sprite.vars["لیست"] == [20], sprite.vars
    assert sprite.vars["طول"] == 1, sprite.vars
    sprite = _run([
        {"def": "list_length", "params": {"list": "ندارم", "var": "طول"},
         "children": []},  # absent list -> 0
        {"def": "list_clear", "params": {"list": "ندارم"}, "children": []},
        {"def": "list_add", "params": {"list": "لیست", "value": "7"},
         "children": []},
        {"def": "list_clear", "params": {"list": "لیست"}, "children": []},
        {"def": "list_length", "params": {"list": "لیست", "var": "طول"},
         "children": []},
    ])
    assert sprite.vars["طول"] == 0, sprite.vars
    assert sprite.vars["لیست"] == [], sprite.vars
    print("OK lists: add (int/float/str), remove, clear, length (0 if absent)")


def test_define_call_interpreter():
    sprite = _run([
        {"def": "define_function", "params": {"name": "my_func"},
         "children": [_say("func!")]},
    ])
    # defining does NOT run the body
    assert sprite.say_text == "", sprite.say_text
    assert "my_func" in sprite.functions
    sprite = _run([
        {"def": "define_function", "params": {"name": "my_func"},
         "children": [_say("func!")]},
        {"def": "call_function", "params": {"name": "my_func"},
         "children": []},
        {"def": "call_function", "params": {"name": "nope"},
         "children": []},  # unknown name: no-op, no crash
    ])
    assert sprite.say_text == "func!", sprite.say_text
    # digit-start names are sanitised the same way on define and call
    sprite = _run([
        {"def": "define_function", "params": {"name": "2fast"},
         "children": [_say("fast!")]},
        {"def": "call_function", "params": {"name": "2fast"},
         "children": []},
    ])
    assert "var_2fast" in sprite.functions, sprite.functions
    assert sprite.say_text == "fast!", sprite.say_text
    print("OK functions: define registers (no run), call runs, unknown no-op")


def test_ask_headless():
    app.STATE.page = None  # no window: must not block, answer ""
    sprite = _run([{"def": "ask", "params": {"text": "اسمت چیه؟"},
                    "children": []}])
    assert sprite.answer == "", sprite.answer
    assert sprite.vars["answer"] == "", sprite.vars
    print("OK ask: headless (no page) returns '' without hanging")


def test_timer():
    sprite = app.RuntimeSprite()
    sprite.timer_start = time.monotonic() - 10  # pretend 10s elapsed
    assert app._safe_eval("timer > 5", sprite) is True
    assert app._safe_eval("timer < 5", sprite) is False
    assert isinstance(app._safe_eval("timer", sprite), float)
    sprite = _run([
        {"def": "reset_timer", "params": {}, "children": []},
        {"def": "if", "params": {"condition": "timer < 5"},
         "children": [_say("fresh")]},
    ])
    assert sprite.say_text == "fresh", sprite.say_text
    # "answer" is visible to conditions too
    sprite.answer = "Siavash"
    assert app._safe_eval("answer == 'Siavash'", sprite) is True
    print("OK timer: reset_timer + 'timer'/'answer' in _safe_eval conditions")


def _all_new_blocks_script():
    return [
        {"def": "goto_xy", "params": {"x": 240, "y": 0}, "children": []},
        {"def": "touching_edge", "params": {}, "children": [_say("edge!")]},
        {"def": "touching_sprite", "params": {"other": "Cat"},
         "children": [_say("near!")]},
        {"def": "ask", "params": {"text": "اسمت چیه؟"}, "children": []},
        {"def": "show_var", "params": {"var": "answer"}, "children": []},
        {"def": "reset_timer", "params": {}, "children": []},
        {"def": "if_else", "params": {"condition": "timer > 5"},
         "children": [_say("slow")], "else_children": [_say("fast")]},
        {"def": "list_add", "params": {"list": "لیست", "value": "1"},
         "children": []},
        {"def": "list_add", "params": {"list": "لیست", "value": "2"},
         "children": []},
        {"def": "list_remove", "params": {"list": "لیست", "index": 1},
         "children": []},
        {"def": "list_length", "params": {"list": "لیست", "var": "طول"},
         "children": []},
        {"def": "show_var", "params": {"var": "طول"}, "children": []},
        {"def": "list_clear", "params": {"list": "لیست"}, "children": []},
        {"def": "list_length", "params": {"list": "لیست", "var": "طول"},
         "children": []},
        {"def": "show_var", "params": {"var": "طول"}, "children": []},
        {"def": "define_function", "params": {"name": "my_func"},
         "children": [_say("func!")]},
        {"def": "call_function", "params": {"name": "my_func"},
         "children": []},
    ]


def test_codegen_all_new_blocks():
    code = codegen.generate_code(_all_new_blocks_script(),
                                 filename="v1_blocks.py")
    assert "SPRITES = {'Cat': sprite}" in code
    assert "timer = _Timer()" in code
    assert "لیست = []" in code
    assert "if sprite.touching_edge():" in code
    assert "if sprite.touching_sprite('Cat'):" in code
    assert "answer = ask('اسمت چیه؟')" in code
    assert "reset_timer()" in code
    assert "لیست.append(1)" in code
    assert "لیست.pop(1 - 1)" in code
    assert "لیست.clear()" in code
    assert "طول = len(لیست)" in code
    assert "def my_func():" in code
    assert "my_func()" in code
    assert "else:" in code and "sprite.say('fast')" in code
    compile(code, "v1_blocks.py", "exec")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "v1_blocks.py"
        path.write_text(code, encoding="utf-8")
        env = dict(os.environ, SDL_VIDEODRIVER="dummy",
                   PYS_DEMO_SECONDS="2", PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, str(path)], input="Siavash\n",
            capture_output=True, text=True, encoding="utf-8",
            env=env, timeout=60)
        assert proc.returncode == 0, proc.stderr[-2000:]
        assert "edge!" in proc.stdout, proc.stdout
        assert "near!" in proc.stdout, proc.stdout
        assert "answer = Siavash" in proc.stdout, proc.stdout
        assert "fast" in proc.stdout, proc.stdout
        assert "slow" not in proc.stdout, proc.stdout
        assert "طول = 1" in proc.stdout, proc.stdout
        assert "طول = 0" in proc.stdout, proc.stdout
        assert "func!" in proc.stdout, proc.stdout
    print("OK codegen: all new blocks compile + run headless (print mode)")


def test_condition_sprite_coords_rewritten():
    """v1.0 regression: the default if condition "x > 0" must not crash
    the exported program — bare sprite coordinates are rewritten to
    sprite.x / sprite.y / sprite.direction / sprite.size."""
    blocks = [
        {"def": "if", "params": {"condition": "x > 0"},
         "children": [{"def": "say", "params": {"text": "right"},
                       "children": []}]},
        {"def": "if", "params": {"condition": "y < 0 and direction == 90"},
         "children": []},
    ]
    code = codegen.generate_code(blocks, filename="v1_coords.py")
    assert "if sprite.x > 0:" in code, code
    assert "if sprite.y < 0 and sprite.direction == 90:" in code, code
    # A user variable named e.g. امتیاز must NOT be rewritten.
    code2 = codegen.generate_code(
        [{"def": "if", "params": {"condition": "امتیاز > 0"},
          "children": []}], filename="v1_coords2.py")
    assert "if امتیاز > 0:" in code2, code2
    compile(code, "v1_coords.py", "exec")
    print("OK codegen: bare x/y/direction/size in conditions -> sprite.*")


if __name__ == "__main__":
    test_new_blocks_registered()
    test_if_else_interpreter()
    test_if_else_codegen()
    test_count_blocks_else()
    test_touching_edge()
    test_touching_sprite()
    test_lists_interpreter()
    test_define_call_interpreter()
    test_ask_headless()
    test_timer()
    test_codegen_all_new_blocks()
    test_condition_sprite_coords_rewritten()
    print("ALL V1 BLOCK TESTS PASSED")

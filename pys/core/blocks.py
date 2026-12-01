"""PyS core — block definitions.

Every block has: id, category, label key, params, a Python template and a
colour (Scratch-style). Templates use {param} placeholders. Container blocks
(repeat / forever / if / if_else) render their children at one deeper indent.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Param:
    name: str
    kind: str  # "number" | "text" | "choice" | "var"
    default: object
    choices: list = field(default_factory=list)


@dataclass
class BlockDef:
    id: str
    category: str
    label_key: str
    params: list
    template: str  # python code, {param} placeholders; children -> {children}
    color: str
    container: bool = False


CATEGORIES = [
    ("event", "#FFBF00"),
    ("motion", "#4C97FF"),
    ("looks", "#9966FF"),
    ("sound", "#CF63CF"),
    ("control", "#FFAB19"),
    ("variables", "#FF8C1A"),
    ("operators", "#59C059"),
]

BLOCKS: list[BlockDef] = [
    # ---- event ----
    BlockDef("when_flag", "event", "when_flag", [],
             "# when green flag clicked (script entry point)\n", "#FFBF00"),
    BlockDef("when_key", "event", "when_key",
             [Param("key", "choice", "space",
                    ["space", "up arrow", "down arrow", "left arrow",
                     "right arrow", "a", "w", "s", "d"])],
             "# when key '{key}' pressed\n", "#FFBF00"),
    # ---- motion ----
    BlockDef("move", "motion", "move",
             [Param("steps", "number", 10)],
             "sprite.move({steps})", "#4C97FF"),
    BlockDef("turn_right", "motion", "turn_right",
             [Param("degrees", "number", 15)],
             "sprite.turn_right({degrees})", "#4C97FF"),
    BlockDef("turn_left", "motion", "turn_left",
             [Param("degrees", "number", 15)],
             "sprite.turn_left({degrees})", "#4C97FF"),
    BlockDef("goto_xy", "motion", "goto_xy",
             [Param("x", "number", 0), Param("y", "number", 0)],
             "sprite.goto({x}, {y})", "#4C97FF"),
    BlockDef("glide_xy", "motion", "glide_xy",
             [Param("secs", "number", 1), Param("x", "number", 100),
              Param("y", "number", 0)],
             "sprite.glide_to({x}, {y}, {secs})", "#4C97FF"),
    BlockDef("change_x", "motion", "change_x",
             [Param("dx", "number", 10)],
             "sprite.change_x({dx})", "#4C97FF"),
    BlockDef("change_y", "motion", "change_y",
             [Param("dy", "number", 10)],
             "sprite.change_y({dy})", "#4C97FF"),
    BlockDef("set_direction", "motion", "set_direction",
             [Param("degrees", "number", 90)],
             "sprite.set_direction({degrees})", "#4C97FF"),
    # ---- looks ----
    BlockDef("say", "looks", "say",
             [Param("text", "text", "سلام!")],
             "sprite.say({text!r})", "#9966FF"),
    BlockDef("say_for", "looks", "say_for",
             [Param("text", "text", "سلام!"), Param("secs", "number", 2)],
             "sprite.say_for({text!r}, {secs})", "#9966FF"),
    BlockDef("show", "looks", "show", [], "sprite.show()", "#9966FF"),
    BlockDef("hide", "looks", "hide", [], "sprite.hide()", "#9966FF"),
    BlockDef("change_size", "looks", "change_size",
             [Param("amount", "number", 10)],
             "sprite.change_size({amount})", "#9966FF"),
    BlockDef("set_size", "looks", "set_size",
             [Param("size", "number", 100)],
             "sprite.set_size({size})", "#9966FF"),
    BlockDef("next_costume", "looks", "next_costume", [],
             "sprite.next_costume()", "#9966FF"),
    # ---- sound ----
    BlockDef("play_sound", "sound", "play_sound",
             [Param("sound", "choice", "Meow",
                    ["Meow", "Pop", "Laser", "Clap", "Boing"])],
             "play_sound({sound!r})", "#CF63CF"),
    BlockDef("set_volume", "sound", "set_volume",
             [Param("volume", "number", 100)],
             "set_volume({volume})", "#CF63CF"),
    BlockDef("stop_sounds", "sound", "stop_sounds", [],
             "stop_all_sounds()", "#CF63CF"),
    # ---- control ----
    BlockDef("wait", "control", "wait",
             [Param("secs", "number", 1)],
             "wait({secs})", "#FFAB19"),
    BlockDef("repeat", "control", "repeat",
             [Param("times", "number", 4)],
             "for _ in range({times}):\n{children}", "#FFAB19",
             container=True),
    BlockDef("forever", "control", "forever", [],
             "while True:\n{children}", "#FFAB19", container=True),
    BlockDef("if", "control", "if",
             [Param("condition", "text", "x > 0")],
             "if {condition}:\n{children}", "#FFAB19", container=True),
    BlockDef("if_else", "control", "if_else",
             [Param("condition", "text", "x > 0")],
             "if {condition}:\n{children}\nelse:\n    pass  # else branch",
             "#FFAB19", container=True),
    BlockDef("stop_all", "control", "stop_all", [],
             "stop_all()", "#FFAB19"),
    # ---- variables ----
    BlockDef("set_var", "variables", "set_var",
             [Param("var", "var", "امتیاز"), Param("value", "text", "0")],
             "{var} = {value}", "#FF8C1A"),
    BlockDef("change_var", "variables", "change_var",
             [Param("var", "var", "امتیاز"), Param("amount", "number", 1)],
             "{var} += {amount}", "#FF8C1A"),
    BlockDef("show_var", "variables", "show_var",
             [Param("var", "var", "امتیاز")],
             "print({var!r}, '=', {var})", "#FF8C1A"),
    # ---- operators ----
    BlockDef("set_random", "operators", "set_random",
             [Param("var", "var", "عدد"),
              Param("min", "number", 1), Param("max", "number", 10)],
             "{var} = random.randint({min}, {max})", "#59C059"),
    BlockDef("op_add", "operators", "op_add",
             [Param("var", "var", "جمع"),
              Param("a", "text", "1"), Param("b", "text", "2")],
             "{var} = {a} + {b}", "#59C059"),
    BlockDef("print_text", "operators", "print_text",
             [Param("text", "text", "سلام دنیا!")],
             "print({text!r})", "#59C059"),
]

BY_ID = {b.id: b for b in BLOCKS}


def blocks_by_category(category: str) -> list[BlockDef]:
    return [b for b in BLOCKS if b.category == category]


def default_params(block_id: str) -> dict:
    """Default parameter values for a fresh block instance."""
    b = BY_ID[block_id]
    return {p.name: p.default for p in b.params}


def new_instance(block_id: str) -> dict:
    """A serialisable block instance: {def, params, children}."""
    return {"def": block_id, "params": default_params(block_id),
            "children": []}

"""Executable XiOS glyph dialect, lowered to the existing typed shell operations.

Expressions are parsed as data. The declared glyph is the invocation; its
handler uses HomeClient's normal pairing, local-model and revision checks.
"""

import ast
from dataclasses import dataclass

from home_client import HOME_PORT, HomeClient, HomeError, PendingStore


class GlyphError(ValueError):
    """A glyph is malformed or has no registered XiOS execution rule."""


@dataclass(frozen=True)
class GlyphCall:
    name: str
    args: tuple[str, ...]


# This is the XiOS operational dialect. It does not redefine the QEC seal,
# constellation.live, Tessera atoms, or FullCycle's separate Ξ.* router.
OPERATIONS = {
    "Ξ.Shell.Status": (0, "read"),
    "Ξ.Home.Status": (0, "read"),
    "Ξ.Home.Models": (0, "read"),
    "Ξ.Home.Threads": (0, "read"),
    "Ξ.Home.New": (1, "write"),
    "Ξ.Home.Turn": (2, "write"),
    "Ξ.Home.Chat": (2, "write"),
    "Ξ.Home.Pending": (0, "read"),
    "Ξ.Home.Recover": (0, "recover"),
    "Ξ.Home.Release": (1, "owner_decision"),
}


def _name(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name) or node.id != "Ξ":
        raise GlyphError("Operational glyphs must be rooted at Ξ")
    return ".".join(["Ξ", *reversed(parts)])


def parse(expression):
    """Accept one exact, registered call with bounded literal string arguments."""
    if not isinstance(expression, str) or not 0 < len(expression) <= 4096:
        raise GlyphError("Give one glyph expression of at most 4096 characters")
    try:
        node = ast.parse(expression, mode="eval").body
    except SyntaxError as exc:
        raise GlyphError("Malformed glyph expression") from exc
    if not isinstance(node, ast.Call) or node.keywords:
        raise GlyphError("Give one registered glyph call with positional literals")
    name = _name(node.func)
    if ast.get_source_segment(expression, node.func) != name:
        raise GlyphError("Use the exact registered glyph spelling")
    rule = OPERATIONS.get(name)
    if rule is None:
        raise GlyphError(f"No XiOS execution rule for {name}; source remains unchanged")
    if len(node.args) != rule[0]:
        raise GlyphError(f"{name} expects {rule[0]} string arguments")
    args = []
    for value in node.args:
        if not isinstance(value, ast.Constant) or type(value.value) is not str:
            raise GlyphError("Glyph arguments must be literal strings; expressions never evaluate")
        if len(value.value) > 2400:
            raise GlyphError("Glyph argument exceeds the Home input bound")
        args.append(value.value)
    return GlyphCall(name, tuple(args))


def execute(expression, *, port=HOME_PORT, token_file=None, prompt_reader=input,
            shell_status=None, store=None, accept_uncertainty=False):
    """Run an operational glyph and return its layer-specific execution receipt."""
    call = parse(expression)
    if accept_uncertainty and call.name != "Ξ.Home.Release":
        raise GlyphError("--accept-uncertainty applies only to Ξ.Home.Release")
    effect = OPERATIONS[call.name][1]
    if call.name == "Ξ.Shell.Status":
        if shell_status is None:
            raise GlyphError("Shell status implementation is unavailable")
        result = shell_status()
    elif call.name == "Ξ.Home.Pending":
        result = {"pending": (store or PendingStore()).read()}
    else:
        client = HomeClient(port, token_file)
        if call.name == "Ξ.Home.Status":
            result = client.status()
        elif call.name == "Ξ.Home.Models":
            result = {"local_models": client.models()}
        elif call.name == "Ξ.Home.Threads":
            result = {"threads": client.threads()}
        elif call.name == "Ξ.Home.New":
            result = client.create(call.args[0], store or PendingStore())
        elif call.name in ("Ξ.Home.Turn", "Ξ.Home.Chat"):
            outbox = store or PendingStore()
            if outbox.read():
                raise HomeError("An unresolved request exists; run Ξ.Home.Recover()")
            try:
                prompt = prompt_reader("You> ")
            except (EOFError, KeyboardInterrupt) as exc:
                raise GlyphError("Turn cancelled before sending") from exc
            result = client.turn(call.args[0], call.args[1], prompt, outbox)
        elif call.name == "Ξ.Home.Recover":
            result = client.recover(store or PendingStore())
        elif call.name == "Ξ.Home.Release":
            result = client.release(store or PendingStore(), call.args[0],
                                    accept_uncertainty=accept_uncertainty)
        else:
            raise GlyphError("No XiOS execution rule")
    return {"schema": "xi.glyph.execution.v1", "dialect": "xi.xios.operational.v1",
            "glyph": call.name, "effect": effect, "state": "executed", "result": result}

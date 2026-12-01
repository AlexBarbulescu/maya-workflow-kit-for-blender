"""Every EnumProperty whose items come from a function returns a list that stays referenced (a module-level list or a
cache), never one built in the return statement: Blender reads the item strings after the function returns, so a
fresh list can be freed first and the menu shows garbage or the operator rejects a valid name."""

import ast
import os
from importlib import import_module

import kit

PACKAGE = os.path.dirname(import_module(kit.MODULE).__file__)


def _sources():
    for base, _dirs, files in os.walk(PACKAGE):
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(base, name)
                with open(path, encoding="utf-8") as f:
                    yield os.path.relpath(path, PACKAGE), ast.parse(f.read())


def _all_functions(trees):
    out = {}
    for rel, tree in trees:
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef):
                out.setdefault(n.name, []).append((rel, n))
    return out


def _bad_returns(func, functions, seen):
    """Return expressions of ``func`` (following calls to package functions) that build a new list."""
    bad = []
    for node in ([ast.Return(func.body)] if isinstance(func, ast.Lambda) else ast.walk(func)):
        if not isinstance(node, ast.Return) or node.value is None:
            continue
        v = node.value
        if isinstance(v, (ast.Name, ast.Attribute, ast.Subscript)):
            continue
        if isinstance(v, ast.Call):
            callee = v.func.attr if isinstance(v.func, ast.Attribute) else getattr(v.func, "id", None)
            targets = functions.get(callee, [])
            if targets:
                for _rel, f in targets:
                    if f not in seen:
                        seen.add(f)
                        bad += _bad_returns(f, functions, seen)
                continue
        bad.append(ast.unparse(v)[:80])
    return bad


def test_enum_item_functions_keep_their_lists():
    trees = list(_sources())
    functions = _all_functions(trees)
    checked, problems = 0, []
    for rel, tree in trees:
        local = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        for call in ast.walk(tree):
            if not (isinstance(call, ast.Call) and
                    (getattr(call.func, "attr", None) or getattr(call.func, "id", None)) == "EnumProperty"):
                continue
            for kw in call.keywords:
                if kw.arg != "items":
                    continue
                v = kw.value
                func = v if isinstance(v, ast.Lambda) else local.get(v.id) if isinstance(v, ast.Name) else None
                if func is None:
                    continue
                checked += 1
                for expr in _bad_returns(func, functions, {func}):
                    problems.append(f"{rel}:{call.lineno} returns {expr}")
    assert checked >= 5, checked
    assert not problems, problems

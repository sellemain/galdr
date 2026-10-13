"""Keep test functions visible to pytest collection."""

import ast
from pathlib import Path


def test_no_test_functions_nested_inside_other_functions():
    tests_dir = Path(__file__).parent
    nested = []
    for path in tests_dir.glob("test_*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for parent in ast.walk(tree):
            if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                nested.extend(
                    f"{path.name}:{child.lineno}:{child.name}"
                    for child in ast.walk(parent)
                    if child is not parent
                    and isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and child.name.startswith("test_")
                )
    assert not nested, f"Nested tests are not collected by pytest: {nested}"

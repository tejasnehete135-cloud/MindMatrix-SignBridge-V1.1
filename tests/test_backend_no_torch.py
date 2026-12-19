import ast
from pathlib import Path


def test_backend_source_does_not_import_torch():
    backend = Path(__file__).resolve().parents[1] / "backend"
    for path in backend.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            else:
                continue
            assert all(
                module != "torch" and not module.startswith("torch.")
                for module in modules
            ), f"torch import found in {path}"

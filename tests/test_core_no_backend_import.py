from pathlib import Path


def test_core_never_imports_backend():
    core = Path(__file__).resolve().parents[1] / "core"
    for path in core.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "backend" not in text

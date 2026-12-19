from pathlib import Path


def test_every_page_loads_shared_design_system():
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    for page in frontend.glob("*.html"):
        content = page.read_text(encoding="utf-8")
        assert "./css/design-tokens.css" in content, page.name
        assert "./css/design-system.css" in content, page.name


def test_shared_styles_are_available():
    css = Path(__file__).resolve().parents[1] / "frontend" / "css"
    assert (css / "design-tokens.css").is_file()
    assert (css / "design-system.css").is_file()

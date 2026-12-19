from pathlib import Path


def test_dashboard_has_topbar_settings_without_a_sidebar():
    page = (Path(__file__).resolve().parents[1] / "frontend/sign-to-text.html").read_text(
        encoding="utf-8"
    )
    assert '<aside class="app-sidebar"' not in page
    assert 'id="topbarSettings"' in page
    assert 'id="dashboardSettings"' not in page
    assert "./css/dashboard-home.css" in page


def test_platform_dashboard_links_have_panels():
    page = (Path(__file__).resolve().parents[1] / "frontend/platform.html").read_text(
        encoding="utf-8"
    )
    for tab in ("practice", "history"):
        assert f'data-panel="{tab}"' in page
    assert 'location.hash.slice(1)' in page

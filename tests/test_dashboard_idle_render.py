import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_repeated_dashboard_status_text_does_not_mutate_dom():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is unavailable; DOM update helper cannot be exercised.")

    helper = (ROOT / "frontend" / "js" / "dom_updates.mjs").as_uri()
    script = f"""
      import {{ setTextIfChanged }} from {helper!r};
      let value = "Idle";
      let writes = 0;
      const element = {{
        get textContent() {{ return value; }},
        set textContent(next) {{ writes += 1; value = next; }},
      }};
      setTextIfChanged(element, "Idle");
      setTextIfChanged(element, "Idle");
      if (writes !== 0) throw new Error(`expected 0 idle writes, received ${{writes}}`);
      setTextIfChanged(element, "Ready");
      setTextIfChanged(element, "Ready");
      if (writes !== 1) throw new Error(`expected 1 changed-state write, received ${{writes}}`);
      console.log(`idle writes: 0; changed-state writes: ${{writes}}`);
    """
    result = subprocess.run(
        [node, "--input-type=module", "-e", script],
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "idle writes: 0; changed-state writes: 1" in result.stdout


def test_dashboard_idle_paths_have_no_polling_or_fixed_backdrop_stack():
    dashboard = (ROOT / "frontend" / "sign-to-text.html").read_text(encoding="utf-8")
    tracker = (ROOT / "frontend" / "js" / "tracker.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "css" / "dashboard.css").read_text(encoding="utf-8")

    assert "setInterval(" not in dashboard
    assert (
        'window.addEventListener("resize", () => HandDetection.resize())' in dashboard
    )
    assert "if (!this.active || !this.landmarker) return;" in tracker
    assert 'class="bg-gradient"' not in dashboard
    assert 'class="orb orb-' not in dashboard
    assert "backdrop-filter: none !important;" in styles
    assert ".sentence-processing[hidden]" in styles
    assert "getModelStatus" not in dashboard
    assert '"/sentence/from-spelling"' in (ROOT / "frontend" / "js" / "api.js").read_text(encoding="utf-8")
    assert "Start conversation" in dashboard

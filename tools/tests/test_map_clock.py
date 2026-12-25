"""The home page map must turn from one view to the next in half a second.

d3 tells a timer's callback how long the timer has run, while a view change is
stamped with the page's clock. Comparing the two once made every change start
far outside its range (a blend of 10 where 0 to 1 is possible) and wait as
long as the page had taken to load.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
VIZ_JS = HERE.parent.parent / "site" / "js" / "viz.js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run viz.js")
def test_a_view_change_starts_at_once_and_stays_in_range():
    run = subprocess.run(["node", str(HERE / "fixtures" / "map_clock.js"), str(VIZ_JS)],
                         capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    blend = json.loads(run.stdout)
    assert blend[0] == 1 and blend[-1] == 0, blend
    assert all(0 <= b <= 1 for b in blend), blend
    assert blend == sorted(blend, reverse=True) and len(set(blend)) == 5, blend

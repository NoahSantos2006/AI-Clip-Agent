from clipbot.agent.nodes import downloader
from clipbot.agent.state import State
import json
from pathlib import Path

STATE_AFTER_RESEARCHER_PATH = Path(__file__).resolve().parent / "fixtures" / "state_after_Researcher.json"

with open(STATE_AFTER_RESEARCHER_PATH, "r") as f:
    state = json.load(f)

def test_downloads():
    resp = downloader(state=state)
    assert resp["Clips_Needed"] == 0
    assert resp["Download_Errors"] == {}
    assert len(resp["Clips"]) == state["Total_Clips"]
    for clip in resp["Clips"]:
        p = clip["path"]
        assert Path(p).exists() and Path(p).stat().st_size > 0
        Path(p).unlink(missing_ok=True)


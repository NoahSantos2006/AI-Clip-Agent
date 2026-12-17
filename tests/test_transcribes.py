from clipbot.agent.nodes import transcriber
from clipbot.agent.state import State
import json
from pathlib import Path
from faster_whisper import WhisperModel

STATE_AFTER_DOWNLOADER_PATH = Path(__file__).resolve().parent / "fixtures" / "state_after_Download Videos.json"
whisper_model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")

with open(STATE_AFTER_DOWNLOADER_PATH, "r") as f:
    state = json.load(f)

def test_transcribes():
    resp = transcriber(state, model=whisper_model)
    assert resp["Transcribe_Progress"] == "finished"
    assert len(resp["Clips"]) == state["Total_Clips"]
    assert resp["Transcribe_Errors"] == {}


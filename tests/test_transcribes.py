from clipbot.agent.nodes import transcriber
import json
from pathlib import Path
from faster_whisper import WhisperModel

from clipbot.agent.state import Clip

STATE_AFTER_DOWNLOADER_PATH = Path(__file__).resolve().parent / "fixtures" / "state_after_Download Videos.json"
whisper_model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")

with open(STATE_AFTER_DOWNLOADER_PATH, "r") as f:
    state = json.load(f)

def test_transcribes():
    resp = transcriber(state, model=whisper_model)
    assert isinstance(resp["Clips"], list[Clip])


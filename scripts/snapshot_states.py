import json
from pathlib import Path
import shutil

from pydantic import BaseModel

from clipbot.agent.graph import app, build_start_state
from clipbot.agent.state import Clip

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
DOWNLOADS = ROOT / "downloads"

def to_jsonable(obj):
    if isinstance(obj, BaseModel):
        return obj.model_dump(mode="json")
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    return obj

def save(path: Path, data) -> None:
    path.write_text(json.dumps(to_jsonable(data), indent=3, default=str), encoding="utf-8")

def main():
    shutil.rmtree(FIXTURES, ignore_errors=True)
    shutil.rmtree(DOWNLOADS, ignore_errors=True)
    FIXTURES.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    state = dict(build_start_state())
    save(FIXTURES / "state_start.json", state)

    for chunk in app.stream(state, stream_mode="updates"):
        for node, update in chunk.items():
            update = update or {}
            state.update(update)

            if node == "Download Videos":
                fixture_clips: list[Clip] = []
                dest = FIXTURES / "downloads"
                dest.mkdir(parents=True, exist_ok=True)
                for clip in state["Clips"]:
                    clip_path = Path(clip["path"])
                    shutil.copy2(clip_path, dest / clip_path.name)
                    fixture_clips.append({**clip, "path": str(dest / clip_path.name)})
                state = {**state, "Clips": fixture_clips}
                update = {**update, "Clips": fixture_clips}

            save(FIXTURES / f"{node}_output.json", update)          # what this node returns
            save(FIXTURES / f"state_after_{node}.json", state)      # what the next node receives

            print(f"saved {node}: {sorted(update)}")


if __name__ == "__main__":
    main()
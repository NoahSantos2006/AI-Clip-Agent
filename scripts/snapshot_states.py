import json
from pathlib import Path
import shutil
import sys
import os
import logging
logger = logging.getLogger(__name__)

from pydantic import BaseModel

from clipbot.agent.graph import app, graph, build_start_state
from clipbot.agent.state import Clip
from clipbot.logging_setup import setup_logging

from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
DOWNLOADS = ROOT / "downloads"
RENDER = ROOT / "render"

OPENAI_SECRET_KEY = os.getenv("OPENAI_SECRET_KEY")
BASE_URL = os.getenv("LLM_BASE_URL")
MODEL = os.getenv("LLM_MAIN_MODEL")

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
    shutil.rmtree(RENDER, ignore_errors= True)
    FIXTURES.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    RENDER.mkdir(parents=True, exist_ok=True)

    state = dict(build_start_state())
    save(FIXTURES / "state_start.json", state)
    ran = []
    for mode, chunk in app.stream(state, stream_mode=["updates", "values"]):
        if mode == "updates":
            for node, _ in chunk.items():
                if node not in ran:
                    ran.append(node)
        else:

            if not ran: continue

            path = FIXTURES / f"state_after_{" + ".join(sorted(ran))}.json"

            # change paths for testing
            if "Download Videos" in ran:

                dest = FIXTURES / "downloads"
                dest.mkdir(parents=True, exist_ok=True)
                for clip in chunk["Clips"]:
                    clip_path = Path(clip["path"])
                    # so we don't copy the same file onto itself
                    if clip_path.parent != dest:       
                        shutil.copy2(clip_path, dest / clip_path.name)
                        clip["path"] = str(dest / clip_path.name)

            if "Video Editor" in ran:
                dest = FIXTURES / "render"
                shutil.rmtree(dest, ignore_errors=True)
                dest.mkdir(parents=True, exist_ok=True)
                for clip in chunk["Clips"]:
                    clip_path = Path(clip["output_path"])
                    ass_path = Path(clip["ass_path"])
                    if clip_path.parent != dest:       
                        shutil.copy2(clip_path, dest / clip_path.name)
                        clip["output_path"] = str(dest / clip_path.name)
                        if os.path.isfile(ass_path):
                            shutil.copy2(ass_path, dest / ass_path.name)
                            clip["ass_path"] = str(dest / ass_path.name)

            save(path=path, data=chunk)
            logger.info("Saved %s nodes in %s.", ran, path)
            ran = []


from clipbot.agent.nodes import moment_picker
    
def run_moment_picker_onwards():

    path = FIXTURES / "state_after_Analyze Audio + Transcribe Videos.json"
    shutil.rmtree(RENDER, ignore_errors= True)
    shutil.rmtree(FIXTURES / "render", ignore_errors=True)
    RENDER.mkdir(parents=True, exist_ok=True)
    (FIXTURES / "render").mkdir(parents=True, exist_ok=True)

    with open(path, "r") as f:
        state = json.load(f)
    ran = []

    cfg = {"configurable": {"thread_id": "fixture-run"}}
    test_app = graph.compile(checkpointer=InMemorySaver())
    llm = ChatOpenAI(api_key=OPENAI_SECRET_KEY, base_url=BASE_URL, model=MODEL)
    state = {**state, **moment_picker(state=state, llm=llm)}
    save(FIXTURES / "state_after_Moment Picker.json", state)
    test_app.update_state(cfg, state, as_node="Moment Picker")
    
    for mode, chunk in test_app.stream(None, cfg, stream_mode=["updates", "values"]):
        if mode == "updates":
            for node, _ in chunk.items():
                if node not in ran:
                    ran.append(node)

        elif mode == "values":

            if not ran: continue
            path = FIXTURES / f"state_after_{" + ".join(sorted(ran))}.json"

            if "Video Editor" in ran:
                dest = FIXTURES / "render"
                dest.mkdir(parents=True, exist_ok=True)
                for clip in chunk["Clips"]:
                    clip_path = Path(clip["output_path"])
                    ass_path = Path(clip["ass_path"])
                    if clip_path.parent != dest:       
                        shutil.copy2(clip_path, dest / clip_path.name)
                        clip["output_path"] = str(dest / clip_path.name)
                        if os.path.isfile(ass_path):
                            shutil.copy2(ass_path, dest / ass_path.name)
                            clip["ass_path"] = str(dest / ass_path.name)

            save(path=path, data=chunk)
            logger.info("Saved %s nodes in %s.", ran, path)
            ran = []
        
if __name__ == "__main__":

    setup_logging()
    run_moment_picker_onwards()
# REGULAR
from pathlib import Path
import json
import logging
logger = logging.getLogger(__name__)

# YT-DLP
from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

# WHISPER
from faster_whisper import WhisperModel

def download_video(url: str) -> dict:
    options = {
        "outtmpl": "downloads/%(extractor)s-%(id)s.%(ext)s",
        "noplaylist": True,
        "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4",
    }

    with YoutubeDL(options) as downloader:
        info = downloader.extract_info(url, download=True)
        heatmap = info.get("heatmap", None)
        duration = info.get("duration") # in seconds

    path = Path(info["requested_downloads"][0]["filepath"]).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Downloaded file is missing: {path}")

    return {
        "Video Path": path,
        "heatmap": heatmap,
        "duration": duration
    }


def transcribe(video_path: Path, model: WhisperModel) -> list[dict]:

    def _segments_to_dicts(segments) -> list[dict]:
        return [
            {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
            "words": [{"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
                    for w in (s.words or [])]}
            for s in segments
        ]

    try:
        segments, _ = model.transcribe(str(video_path), word_timestamps=True, vad_filter=True)
        return _segments_to_dicts(segments)   # the error happens here, while iterating
    except IndexError:
        logger.warning("word alignment failed for %s; retrying without word timestamps", video_path)
        segments, _ = model.transcribe(str(video_path), word_timestamps=False, vad_filter=True)
        return _segments_to_dicts(segments)

if __name__ == "__main__":

    vid_path = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures" / "clip.mp4"
    model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
    transcribe(video_path=vid_path, model=model)
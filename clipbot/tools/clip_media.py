# REGULAR
from pathlib import Path
import json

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

def transcribe(video_path: Path, model: WhisperModel) -> str:

    segments, _ = model.transcribe(str(video_path), word_timestamps=True, vad_filter=True, log_progress=True)

    transcript = [
        {
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
            "words": [
                {"start": round(w.start, 2), "end": round(w.end, 2), "word": w.word.strip()}
                for w in (seg.words or [])
            ],
        }
        for seg in segments
    ]

    return transcript

if __name__ == "__main__":

    vid_path = Path(__file__).resolve().parent.parent.parent / "tests" / "fixtures" / "clip.mp4"
    model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
    transcribe(video_path=vid_path, model=model)
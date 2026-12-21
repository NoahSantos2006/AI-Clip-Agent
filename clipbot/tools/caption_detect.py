"""Collect evidence for "does the source already have burned-in captions?".

Plumbing only. It samples a few frames inside the cut, OCRs the lower part of each
frame, and pairs that text with what Whisper heard around the same moment.
Deciding yes/no from this evidence (fuzzy match + threshold) is has_burned_captions(),
which Noah writes in the Editor.

  grab_frame()          one PNG frame at time t, cropped to the lower part of the SOURCE frame
  ocr_text()            local OCR (RapidOCR, ONNX on CPU) -> the text it read
  caption_evidence()    n frames across the cut -> [{"t", "ocr_text", "spoken_text"}]

Install: pip install rapidocr onnxruntime rapidfuzz
(rapidfuzz is for Noah's matcher, not used here.)
"""
from pathlib import Path
import subprocess
import logging
import re
from rapidfuzz import fuzz

from clipbot.tools.render import _words_in_window
from clipbot.agent.state import Clip
from clipbot.config import FUZZ_PARTIAL_THRESHOLD

logger = logging.getLogger(__name__)

BOTTOM_FRACTION = 0.4   # OCR the lower 40% of the source frame, where creators put captions
SPOKEN_WINDOW = 1.5     # seconds either side of a frame to collect Whisper words
MIN_SCORE = 0.6         # drop OCR boxes the model itself isn't sure about

_engine = None


def _ocr_engine():
    """Load RapidOCR once (it loads three ONNX models, ~1 s), then reuse it."""
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR
        _engine = RapidOCR()
    return _engine


def grab_frame(video_path: Path, t: float, bottom_fraction: float = BOTTOM_FRACTION) -> bytes:
    """Return one frame at t seconds as PNG bytes, cropped to the bottom part of the frame.

    -ss before -i seeks by keyframe first, so this is fast even deep into a long VOD.
    bottom_fraction=1.0 keeps the whole frame (e.g. vertical sources with mid-screen captions).
    """
    crop = f"crop=iw:ih*{bottom_fraction}:0:ih*{1 - bottom_fraction}"
    cmd = [
        "ffmpeg", "-v", "error",
        "-ss", f"{t:.3f}", "-i", str(video_path),
        "-frames:v", "1", "-vf", crop,
        "-f", "image2pipe", "-vcodec", "png", "-",
    ]
    result = subprocess.run(cmd, check=True, capture_output=True)
    if not result.stdout:
        raise ValueError(f"No frame at {t:.2f}s in {video_path}")
    return result.stdout


def ocr_text(png: bytes, min_score: float = MIN_SCORE) -> str:
    """OCR one image; return the confident text boxes joined top-to-bottom ('' if none)."""
    result = _ocr_engine()(png)
    if not result.txts:
        return ""
    return " ".join(txt for txt, score in zip(result.txts, result.scores) if score >= min_score)


def get_sample_times(cut_start: float, cut_end: float, n_frames: int = 5) -> list[float]:
    """n evenly spaced times strictly inside the cut (skips the very first/last moment)."""
    step = (cut_end - cut_start) / (n_frames + 1)
    return [cut_start + step * (i + 1) for i in range(n_frames)]


def spoken_near(transcript: list[dict], t: float, window: float = SPOKEN_WINDOW) -> str:
    """Whisper words spoken within +-window seconds of t, as one string."""
    words = _words_in_window(transcript, t - window, t + window)
    return " ".join(w["word"] for w in words)

def caption_evidence(video_path: Path, transcript: list[dict], cut_start: float, cut_end: float,
                     n_frames: int = 10, bottom_fraction: float = BOTTOM_FRACTION) -> list[dict]:
    """For n frames in [cut_start, cut_end]: what's written on screen vs what was said.

    Returns [{"t": 12.3, "ocr_text": "NO WAY BRO", "spoken_text": "no way bro what"}].
    A frame that ffmpeg or OCR fails on is skipped (logged), so the list can be shorter than n.
    """
    evidence = []
    for t in get_sample_times(cut_start, cut_end, n_frames):
        try:
            text = ocr_text(grab_frame(video_path, t, bottom_fraction))
        except (subprocess.CalledProcessError, ValueError) as exc:
            logger.warning("frame grab/OCR failed at %.2fs in %s: %s", t, video_path, exc)
            continue
        evidence.append({"t": round(t, 2), "ocr_text": text, "spoken_text": spoken_near(transcript, t)})
    return evidence

WORD_MATCH_THRESHOLD = 80   # fuzz.ratio for one OCR word vs one spoken word
FRAME_MATCH_FRACTION = 0.5  # share of a frame's OCR words that must match
MIN_WORD_LEN = 3            # shorter words match by chance; ignored

def _normalize(text: str) -> str:
    text = re.sub(r"\*[^*]*\*|\[[^\]]*\]", " ", text)   # drop action tags like *JUMPING*
    return " ".join(re.sub(r"[^a-z0-9' ]", " ", text.lower()).split())

def _frame_matches(ocr_text: str, spoken_text: str) -> bool | None:
    """True/False if the frame's text follows the speech, None if the frame has no usable text."""
    words = [w for w in _normalize(ocr_text).split() if len(w) >= MIN_WORD_LEN]
    if not words:
        return None
    spoken_words = _normalize(spoken_text).split()
    matched = sum(any(fuzz.ratio(w, s) >= WORD_MATCH_THRESHOLD for s in spoken_words) for w in words)
    return matched / len(words) >= FRAME_MATCH_FRACTION

def has_burned_captions(evidence: list[dict]) -> bool:
    """Majority vote over frames with text; needs at least 2 such frames."""
    votes = [v for f in evidence if (v := _frame_matches(f["ocr_text"], f["spoken_text"])) is not None]
    return len(votes) >= 2 and sum(votes) > len(votes) / 2




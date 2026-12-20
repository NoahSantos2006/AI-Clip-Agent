"""Cut a moment out of a source video, make it vertical (1080x1920) and burn in captions.

Two steps:
  make_ass()     Whisper transcript (from clip_media.transcribe) -> .ass caption file,
                 timed relative to the CUT (cut_start becomes 0:00).
  render_clip()  one ffmpeg call: seek to cut_start, blurred-background vertical frame,
                 burn the .ass captions, encode on the GPU (h264_nvenc).
"""
from pathlib import Path
import subprocess
import logging

logger = logging.getLogger(__name__)

WIDTH, HEIGHT = 1080, 1920
MAX_GAP = 0.6          # seconds of silence that forces a new caption line
HOLD_GAP = 0.3         # keep a line on screen until the next one if the gap is shorter

# Caption look. Sizes are in output pixels because PlayResX/Y = 1080x1920.
# Colours are &HAABBGGRR (alpha, blue, green, red). Alignment 2 = bottom centre;
# MarginV lifts it above TikTok's own UI (caption/buttons at the bottom).
ASS_HEADER = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Arial,88,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ass_time(seconds: float) -> str:
    """0:00:01.23 (ASS uses centiseconds)."""
    cs = max(0, round(seconds * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6_000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _clean(text: str) -> str:
    # { } start override tags and \ starts escapes in ASS, so strip them from spoken text
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def _words_in_window(transcript: list[dict], cut_start: float, cut_end: float) -> list[dict]:
    """Flatten segments to words inside [cut_start, cut_end], shifted so cut_start = 0.

    If a segment has no word timestamps (the transcriber's IndexError fallback),
    spread its text evenly across the segment's duration.
    """
    words = []
    for seg in transcript:
        seg_words = seg.get("words") or []
        if not seg_words:
            tokens = seg.get("text", "").split()
            if not tokens:
                continue
            step = (seg["end"] - seg["start"]) / len(tokens)
            seg_words = [{"start": seg["start"] + i * step, "end": seg["start"] + (i + 1) * step, "word": t}
                         for i, t in enumerate(tokens)]
        for w in seg_words:
            if w["end"] <= cut_start or w["start"] >= cut_end:
                continue
            words.append({
                "start": max(w["start"], cut_start) - cut_start,
                "end": min(w["end"], cut_end) - cut_start,
                "word": _clean(w["word"]),
            })
    return [w for w in words if w["word"]]


def _group_lines(words: list[dict], words_per_line: int) -> list[dict]:
    """Group words into short caption lines; a long pause starts a new line."""
    lines, current = [], []
    for w in words:
        if current and (len(current) == words_per_line or w["start"] - current[-1]["end"] > MAX_GAP):
            lines.append(current)
            current = []
        current.append(w)
    if current:
        lines.append(current)

    out = [{"start": ln[0]["start"], "end": ln[-1]["end"], "text": " ".join(w["word"] for w in ln)}
           for ln in lines]
    # avoid flicker: hold a line until the next one when the gap is tiny
    for a, b in zip(out, out[1:]):
        if 0 < b["start"] - a["end"] < HOLD_GAP:
            a["end"] = b["start"]
    return out


def make_ass(transcript: list[dict], cut_start: float, cut_end: float, ass_path: Path,
             words_per_line: int = 3, uppercase: bool = True) -> Path:
    """Write TikTok-style captions for the cut window to ass_path. Returns the path.

    transcript: clip_media.transcribe() output (segments with "words").
    Timestamps in the file are relative to the cut, because the rendered clip starts at 0.
    """
    lines = _group_lines(_words_in_window(transcript, cut_start, cut_end), words_per_line)
    events = []
    for ln in lines:
        text = ln["text"].upper() if uppercase else ln["text"]
        events.append(f"Dialogue: 0,{_ass_time(ln['start'])},{_ass_time(ln['end'])},Caption,,0,0,0,,{text}")

    ass_path = Path(ass_path)
    ass_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.write_text(ASS_HEADER + "\n".join(events) + "\n", encoding="utf-8")
    logger.info("wrote %d caption lines to %s", len(events), ass_path)
    return ass_path


def render_clip(video_path: Path, cut_start: float, cut_end: float, output_path: Path,
                ass_path: Path | None = None, encoder: str = "h264_nvenc") -> Path:
    """Cut [cut_start, cut_end] from video_path into a 1080x1920 mp4 with burned-in captions.

    encoder: "h264_nvenc" (GPU, PC) or "libx264" (CPU, works anywhere).
    Raises subprocess.CalledProcessError if ffmpeg fails (stderr is logged).
    """
    if cut_end <= cut_start:
        raise ValueError(f"cut_end ({cut_end}) must be after cut_start ({cut_start})")

    video_path = Path(video_path).resolve()
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # background: zoom to fill the frame + blur; foreground: full width, centred
    vf = (
        f"[0:v]split[a][b];"
        f"[a]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},boxblur=20[bg];"
        f"[b]scale={WIDTH}:-2[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2"
    )
    cwd = None
    if ass_path is not None:
        # Windows paths ("C:\...") break ffmpeg's filter parser, so run ffmpeg from the
        # caption file's folder and pass only its file name.
        ass_path = Path(ass_path).resolve()
        cwd = ass_path.parent
        vf += f",subtitles='{ass_path.name}'"
    vf += ",format=yuv420p[v]"

    quality = ["-cq", "23", "-preset", "p5"] if encoder == "h264_nvenc" else ["-crf", "21", "-preset", "veryfast"]
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-ss", f"{cut_start:.3f}", "-to", f"{cut_end:.3f}", "-i", str(video_path),
        "-filter_complex", vf,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", encoder, *quality,
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",          # metadata at the front: plays before fully downloaded
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, cwd=cwd)
    except subprocess.CalledProcessError as exc:
        logger.error("ffmpeg failed for %s: %s", video_path, exc.stderr.strip())
        raise
    if not output_path.is_file():
        raise FileNotFoundError(f"Rendered file is missing: {output_path}")
    return output_path

"""Per-second audio loudness for a video file (signal for the moment picker).

Streams audio out of the video with ffmpeg (so a 2-hour stream never has to sit
in RAM at once), then uses librosa to compute RMS loudness for each second.
"""
import subprocess

import librosa
import numpy as np

SAMPLE_RATE = 8_000        # loudness doesn't need speech quality; low rate = fast + small
CHUNK_SECONDS = 60         # how much audio to process per read


def audio_loudness_per_second(video_path: str) -> list[dict]:
    """Return one entry per second: {"second", "db", "score"}.

    db:    loudness in dBFS (0 = max possible, quieter = more negative)
    score: 0-1 percentile rank within this video (1.0 = loudest second),
           so it can be compared/combined with the heatmap value (also 0-1)
    """
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(video_path),
        "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-f", "f32le", "pipe:1",              # raw 32-bit float mono samples to stdout
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    rms_values: list[np.ndarray] = []
    bytes_per_chunk = SAMPLE_RATE * CHUNK_SECONDS * 4   # 4 bytes per float32 sample
    while True:
        raw = proc.stdout.read(bytes_per_chunk)
        if not raw:
            break
        samples = np.frombuffer(raw, dtype=np.float32)
        if len(samples) < SAMPLE_RATE:                   # leftover < 1s at the very end
            break
        # one frame per second: frame = hop = SAMPLE_RATE samples, no padding
        rms = librosa.feature.rms(
            y=samples, frame_length=SAMPLE_RATE, hop_length=SAMPLE_RATE, center=False
        )[0]
        rms_values.append(rms)

    proc.stdout.close()
    stderr = proc.stderr.read().decode(errors="replace")
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed on {video_path}: {stderr.strip()}")
    if not rms_values:
        return []                                        # no audio track

    rms_all = np.concatenate(rms_values)
    db = librosa.amplitude_to_db(rms_all, ref=1.0, top_db=None)   # dBFS
    db = np.maximum(db, -100.0)                                    # floor digital silence

    # percentile rank: robust to one freak spike, always spans 0-1
    # (ties share the same score, so equal-volume seconds aren't ranked randomly)
    ranks = np.searchsorted(np.sort(db), db, side="left")
    score = ranks / max(len(db) - 1, 1)

    return [
        {"second": i, "db": round(float(d), 1), "score": round(float(s), 3)}
        for i, (d, s) in enumerate(zip(db, score))
    ]


if __name__ == "__main__":
    import sys
    result = audio_loudness_per_second(sys.argv[1])
    loudest = sorted(result, key=lambda r: r["db"], reverse=True)[:10]
    print(f"{len(result)} seconds analysed. Loudest 10:")
    for r in loudest:
        print(r)

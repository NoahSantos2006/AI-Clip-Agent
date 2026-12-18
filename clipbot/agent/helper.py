from clipbot.agent.state import Clip, HeatBucket

def format_transcript(clip: Clip) -> str:
    """Turn clip's transcript into [start-end] text value lines for the prompt"""
    transcript = []
    for chunk in clip["transcript"]:
        text_start = chunk["start"]
        text_end = chunk["end"]
        text = chunk["text"].strip()
        transcript.append(f"[{text_start:.1f}-{text_end:.1f}] {text}")
    transcript = "\n".join(transcript)

    return transcript

def format_heatmap(heatmap: list[HeatBucket] | None, top_n: int | None = 15) -> str:
    """Turn yt-dlp heatmap buckets into '[start-end] value' lines for the prompt.

    top_n keeps only the hottest buckets (shown back in time order) to save tokens.
    None = send every bucket.
    """
    if not heatmap:
        return "none available"

    buckets = heatmap
    if top_n is not None:
        buckets = sorted(heatmap, key=lambda b: b["value"], reverse=True)[:top_n]
        buckets.sort(key=lambda b: b["start_time"])

    return "\n".join(
        f"[{b['start_time']:.1f}-{b['end_time']:.1f}] {b['value']:.2f}"
        for b in buckets
    )
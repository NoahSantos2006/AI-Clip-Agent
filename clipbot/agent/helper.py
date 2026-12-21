from clipbot.agent.state import Clip, HeatBucket, State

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

def format_metadata(metadata: dict | None, max_desc_chars: int = 500,
                    max_tags: int = 15) -> str:
    """Turn a YouTube video record (from the fetcher) into prompt lines:
    title, description, tags, and top comments. Twitch clips pass {}.

    Description and tags are trimmed to save tokens.
    """
    if not metadata:
        return "none available"

    snippet = metadata.get("snippet", {})
    title = snippet.get("title", "").strip() or "none"

    description = " ".join(snippet.get("description", "").split())  # collapse newlines
    if len(description) > max_desc_chars:
        description = description[:max_desc_chars].rstrip() + "..."
    description = description or "none"

    tags = ", ".join(snippet.get("tags", [])[:max_tags]) or "none"

    comment_lines = []
    for thread in metadata.get("Comments", []):
        top = thread["snippet"]["topLevelComment"]["snippet"]
        text = " ".join(top.get("textDisplay", "").split())
        likes = top.get("likeCount", 0)
        comment_lines.append(f"- ({likes} likes) {text}")
    comments = "\n".join(comment_lines) or "none"

    return (
        f"Title: {title}\n"
        f"Description: {description}\n"
        f"Tags: {tags}\n"
        f"Top comments:\n{comments}"
    )

def get_metadata(upload_id: str, source, state: State) -> dict:

    metadata = state[f"{source}_data"]
    for channel_id in metadata:
        for vid in metadata[channel_id]['Videos']:
            if upload_id == vid["id"]:
                return vid



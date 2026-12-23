import os
import re
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")
BASE = "https://www.googleapis.com/youtube/v3"
TIMEOUT = 10  # seconds
MAX_SOURCE_SECONDS = 3600  # skip source videos longer than 60 min

_ISO_DURATION = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")


def duration_seconds(iso: str | None) -> int | None:
    """'PT2H22M11S' -> 8531. None if missing or unparseable."""
    m = _ISO_DURATION.fullmatch(iso or "")
    if not m:
        return None
    d, h, mins, s = (int(g or 0) for g in m.groups())
    return d * 86400 + h * 3600 + mins * 60 + s

def is_age_restricted(video: dict) -> bool:
    """True if YouTube marks the video 18+ (yt-dlp can't download it without sign-in)."""
    rating = video.get("contentDetails", {}).get("contentRating", {})
    return rating.get("ytRating") == "ytAgeRestricted"


# Returns YouTube's response as a Python dictionary.
def yt_get(resource: str, params: dict) -> dict:
    """GET one Data API resource, fail loudly on errors, return the JSON."""
    resp = requests.get(
        f"{BASE}/{resource}",
        params={**params, "key": API_KEY},  # copy params + add key
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


# Returns the ID of the playlist that contains the channel's uploads.
def get_uploads_id(channel_id: str) -> str:
    """UC... channel ID -> UU... uploads playlist ID (1 unit)."""
    data = yt_get("channels", {"part": "contentDetails", "id": channel_id})
    return data["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]


# Returns the IDs of videos uploaded to the playlist within the given time window.
def list_recent_video_ids(uploads_id: str, since_hours: int = 48) -> list[str]:
    """Video IDs uploaded in the last `since_hours` (1 unit per page of 50)."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=since_hours)
    video_ids = []
    page_token = None

    while True:
        params = {"part": "contentDetails", "playlistId": uploads_id, "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token
        data = yt_get("playlistItems", params)

        for item in data["items"]:
            details = item["contentDetails"]
            published_str = details.get("videoPublishedAt")
            if published_str is None:  # private/deleted videos have no date
                continue
            published = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
            if published < cutoff:
                return video_ids  # newest first, so everything after is older
            video_ids.append(details["videoId"])

        page_token = data.get("nextPageToken")
        if not page_token:
            return video_ids  # no more pages


# Returns video records with details such as titles, view counts, and durations.
def get_videos(video_ids: list[str]) -> list[dict]:

    """Full video data, 50 IDs per call (1 unit each)."""
    videos = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i + 50]
        data = yt_get("videos", {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(batch),
        })
        videos.extend(data["items"])
        
    return videos


# Returns comment threads for a video, ordered by relevance.
def get_top_comments(video_id: str, max_results: int = 2) -> list[dict]:
    """Top comments (for timestamp signals later). 403 if comments are off."""
    try:
        data = yt_get("commentThreads", {
            "part": "snippet",
            "videoId": video_id,
            "order": "relevance",
            "maxResults": max_results,
            "textFormat": "plainText",
        })
    except requests.HTTPError as exc:
        response = exc.response
        error = response.json().get("error", {})

        for err in error["errors"]:
            if err['reason'] == 'commentsDisabled':
                return []
            else:
                raise
            
    return data["items"]


# Returns detailed video records for a channel's recent uploads.
def fetch_youtube_videos(channel_id: str, since_hours: int = 48, max_amount_of_videos: int = 3,
                         max_seconds: int = MAX_SOURCE_SECONDS) -> list[dict]:
    """A channel's recent uploads, keeping only videos between 1s and max_seconds long
    that are not age-restricted."""
    uploads_id = "UU" + channel_id[2:]  # same as get_uploads_id, 0 units
    ids = list_recent_video_ids(uploads_id, since_hours)

    kept = []
    for vid in get_videos(ids):
        secs = duration_seconds(vid.get("contentDetails", {}).get("duration"))
        if secs is None or not (60 <= secs <= max_seconds):
            continue  # too long, live/upcoming (P0D), or no duration
        if is_age_restricted(vid):
            continue  # needs a signed-in account to download
        vid["duration_s"] = secs
        kept.append(vid)
    return kept[:max_amount_of_videos]


# Returns channels ranked by total views on their recent videos in one search page.
def fetch_trending_youtube_channels(since_hours: int = 48, limit: int = 10) -> list[dict]:
    """Rank channels by views summed across their uploads in one search page.

    The search samples up to 50 videos published during the lookback window,
    ordered by view count. The score covers the videos with public view counts.
    """
    if since_hours <= 0:
        raise ValueError("since_hours must be positive")
    if not 1 <= limit <= 50:
        raise ValueError("limit must be between 1 and 50")

    cutoff = datetime.now(timezone.utc) - timedelta(hours=since_hours)
    search = yt_get("search", {
        "part": "snippet",
        "type": "video",
        "order": "viewCount",
        "publishedAfter": cutoff.isoformat(timespec="seconds"),
        "maxResults": 50,
    })
    video_ids = list(dict.fromkeys(item["id"]["videoId"] for item in search["items"]))

    channels = {}
    for video in get_videos(video_ids):
        view_count = video.get("statistics", {}).get("viewCount")
        if view_count is None:
            continue

        snippet = video["snippet"]
        channel_id = snippet["channelId"]
        if channel_id not in channels:
            channels[channel_id] = {
                "channel_id": channel_id,
                "channel_title": snippet["channelTitle"],
                "views_on_matched_uploads": 0,
                "matched_video_count": 0,
            }
        channel = channels[channel_id]
        channel["views_on_matched_uploads"] += int(view_count)
        channel["matched_video_count"] += 1

    return sorted(
        channels.values(),
        key=lambda channel: (-channel["views_on_matched_uploads"], channel["channel_id"]),
    )[:limit]


if __name__ == "__main__":

    youtube_data = {}
    channel_id = "UCoGIPQ7M4NWai7LRgRhaSOg"
    youtuber_name = "NotYourAverageFlight"
    youtube_data[channel_id] = {"Name": youtuber_name, "Videos": []}
    vids = fetch_youtube_videos(channel_id=channel_id)
    for vid in vids:
        vid["Comments"] = get_top_comments(video_id=vid["id"])
        youtube_data[channel_id]["Videos"].append(vid)

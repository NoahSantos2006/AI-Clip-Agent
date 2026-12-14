import os
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")
BASE = "https://www.googleapis.com/youtube/v3"
TIMEOUT = 10  # seconds

FLIGHT_CHANNEL_ID = "UCoGIPQ7M4NWai7LRgRhaSOg"


def yt_get(resource: str, params: dict) -> dict:
    """GET one Data API resource, fail loudly on errors, return the JSON."""
    resp = requests.get(
        f"{BASE}/{resource}",
        params={**params, "key": API_KEY},  # copy params + add key
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


def get_uploads_id(channel_id: str) -> str:
    """UC... channel ID -> UU... uploads playlist ID (1 unit)."""
    data = yt_get("channels", {"part": "contentDetails", "id": channel_id})
    return data["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]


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


def get_top_comments(video_id: str, max_results: int = 20) -> list[dict]:
    """Top comments (for timestamp signals later). 403 if comments are off."""
    data = yt_get("commentThreads", {
        "part": "snippet",
        "videoId": video_id,
        "order": "relevance",
        "maxResults": max_results,
        "textFormat": "plainText",
    })
    return data["items"]


def fetch_youtube_videos(channel_id: str, since_hours: int = 48) -> list[dict]:
    """Everything a channel uploaded in the last `since_hours`."""
    uploads_id = "UU" + channel_id[2:]  # same as get_uploads_id, 0 units
    ids = list_recent_video_ids(uploads_id, since_hours)
    return get_videos(ids)


if __name__ == "__main__":

    vids = fetch_youtube_videos(FLIGHT_CHANNEL_ID, since_hours=72)
    print(f"{len(vids)} videos")
    for v in vids:
        print(v["snippet"]["publishedAt"], v["statistics"].get("viewCount"),
              v["contentDetails"]["duration"], v["snippet"]["title"])
"""Reddit fetchers: clip posts from subs like r/LivestreamFail, plus trend signals.

Access (late 2026): new Reddit OAuth apps need manual approval, so by default
this uses the public .json endpoints, which need no key. They work from a home
IP (your PC/laptop) but Reddit blocks most cloud/datacenter IPs, and the
unauthenticated limit is low, so we sleep between calls.
If you ever get approved, set REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET in .env
and the same functions switch to oauth.reddit.com automatically.
"""
import os
import re
import time
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

load_dotenv()
CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
# Reddit rejects generic user agents. Format they ask for: platform:app:version (by /u/name)
USER_AGENT = os.getenv("REDDIT_USER_AGENT", "windows:ai-clip-agent:0.1")
TIMEOUT = 10  # seconds
MIN_GAP_S = 6.0  # ~10 req/min, safe for unauthenticated use

_last_call = [0.0]
_token = {"value": None, "expires": 0.0}

# Hosts we know how to download later (yt-dlp handles all of these).
CLIP_HOSTS = re.compile(
    r"(clips\.twitch\.tv|twitch\.tv/\w+/clip|kick\.com/.+clip|streamable\.com|"
    r"youtube\.com|youtu\.be|v\.redd\.it|x\.com|twitter\.com)", re.I)


def _get_token() -> str:
    """Application-only OAuth token (only used if client id/secret are set)."""
    if _token["value"] and time.time() < _token["expires"] - 60:
        return _token["value"]
    resp = requests.post(
        "https://www.reddit.com/api/v1/access_token",
        auth=(CLIENT_ID, CLIENT_SECRET),
        data={"grant_type": "client_credentials"},
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    _token["value"] = data["access_token"]
    _token["expires"] = time.time() + data["expires_in"]
    return _token["value"]


def reddit_get(path: str, params: dict | None = None) -> dict:
    """GET a listing like '/r/LivestreamFail/top'. Rate-limited, fails loudly."""
    wait = MIN_GAP_S - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    headers = {"User-Agent": USER_AGENT}
    if CLIENT_ID and CLIENT_SECRET:
        url = f"https://oauth.reddit.com{path}"
        headers["Authorization"] = f"Bearer {_get_token()}"
    else:
        url = f"https://www.reddit.com{path}.json"
    resp = requests.get(url, params={**(params or {}), "raw_json": 1},
                        headers=headers, timeout=TIMEOUT)
    _last_call[0] = time.time()
    resp.raise_for_status()
    return resp.json()


def fetch_subreddit_posts(subreddit: str, sort: str = "top", time_filter: str = "day",
                          limit: int = 50) -> list[dict]:
    """Posts from a subreddit. sort: hot | new | top | rising.
    time_filter (only for top): hour | day | week | month | year | all."""
    params = {"limit": min(limit, 100)}
    if sort == "top":
        params["t"] = time_filter
    posts, after = [], None
    while len(posts) < limit:
        if after:
            params["after"] = after
        data = reddit_get(f"/r/{subreddit}/{sort}", params)["data"]
        posts.extend(child["data"] for child in data["children"])
        after = data.get("after")
        if not after:
            break
    return posts[:limit]


def get_media_url(post: dict) -> str | None:
    """The video link a post points to, or None for text/image posts."""
    url = post.get("url_overridden_by_dest") or post.get("url") or ""
    if CLIP_HOSTS.search(url):
        return url
    return None


def get_duration_s(post: dict) -> float | None:
    """Only Reddit-hosted video (v.redd.it) tells us its length up front."""
    video = (post.get("secure_media") or post.get("media") or {}).get("reddit_video")
    return float(video["duration"]) if video and video.get("duration") else None


def fetch_reddit_clips(subreddit: str = "LivestreamFail", time_filter: str = "day",
                       limit: int = 50) -> list[dict]:
    """Top video posts of a sub (skips text/image posts and NSFW)."""
    posts = fetch_subreddit_posts(subreddit, "top", time_filter, limit)
    return [p for p in posts if get_media_url(p) and not p.get("over_18")]


def normalize_reddit_post(post: dict) -> dict:
    """Reddit post -> a row for save_clips().
    `streamer` is LSF's flair (usually the streamer's name); None elsewhere.
    `views` is the post score, Reddit doesn't expose view counts."""
    return {
        "source": "reddit",
        "source_id": post["id"],
        "streamer": post.get("link_flair_text"),
        "title": post["title"],
        "url": get_media_url(post),
        "views": post.get("score"),
        "created_at": datetime.fromtimestamp(post["created_utc"], tz=timezone.utc),
        "duration_s": get_duration_s(post),
        "raw": post,
    }


# ---- trend signals -------------------------------------------------------

def get_rising_posts(subreddit: str = "popular", limit: int = 25) -> list[dict]:
    """What's climbing right now. r/popular = site-wide; or pass any sub."""
    return fetch_subreddit_posts(subreddit, "rising", limit=limit)


if __name__ == "__main__":
    for p in fetch_reddit_clips("LivestreamFail", "day", limit=10):
        print(p["score"], p.get("link_flair_text"), get_media_url(p), "|", p["title"])

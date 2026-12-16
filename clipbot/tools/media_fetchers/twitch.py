"""Twitch Helix fetchers: clips per streamer, plus top games/streams for trends.

Auth: app access token (client credentials). Create an app at
https://dev.twitch.tv/console and put TWITCH_CLIENT_ID / TWITCH_CLIENT_SECRET
in .env. App tokens last ~60 days; we just fetch one per run and cache it.
"""
import os
import time
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

load_dotenv()
CLIENT_ID = os.getenv("TWITCH_CLIENT_ID")
CLIENT_SECRET = os.getenv("TWITCH_CLIENT_SECRET")
BASE = "https://api.twitch.tv/helix"
TOKEN_URL = "https://id.twitch.tv/oauth2/token"
TIMEOUT = 10  # seconds

_token = {"value": None, "expires": 0.0}  # module-level cache


# Returns the access token used to make Twitch API requests.
def get_app_token() -> str:
    """Client-credentials token, reused until ~1 min before it expires."""
    if _token["value"] and time.time() < _token["expires"] - 60:
        return _token["value"]
    resp = requests.post(TOKEN_URL, data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "client_credentials",
    }, timeout=TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    _token["value"] = data["access_token"]
    _token["expires"] = time.time() + data["expires_in"]
    return _token["value"]


# Returns Twitch's response as a Python dictionary.
def helix_get(resource: str, params: dict | list) -> dict:
    """GET one Helix resource. `params` can be a list of tuples for repeated keys
    (e.g. [("login", "a"), ("login", "b")])."""
    resp = requests.get(
        f"{BASE}/{resource}",
        params=params,
        headers={"Client-Id": CLIENT_ID, "Authorization": f"Bearer {get_app_token()}"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


# Returns a dictionary mapping each Twitch username it finds to its user ID.
def get_user_ids(logins: list[str]) -> dict[str, str]:
    """{"kaicenat": "641972806", ...} for up to 100 logins per call."""
    ids = {}
    for i in range(0, len(logins), 100):
        batch = [("login", name.lower()) for name in logins[i:i + 100]]
        for user in helix_get("users", batch)["data"]:
            ids[user["login"]] = user["id"]
    return ids


# Returns a streamer's most-viewed clips made within the given time window.
def fetch_twitch_clips(broadcaster_login: str, since_hours: int = 48,
                       limit: int = 2) -> list[dict]:
    """Most-viewed clips of one streamer made in the last `since_hours`.

    Helix returns them sorted by view_count (desc), 100 max per page.
    """
    broadcaster_id = get_user_ids([broadcaster_login]).get(broadcaster_login.lower())
    if broadcaster_id is None:
        raise ValueError(f"Twitch user not found: {broadcaster_login}")

    now = datetime.now(timezone.utc)
    params = {
        "broadcaster_id": broadcaster_id,
        "started_at": (now - timedelta(hours=since_hours)).isoformat().replace("+00:00", "Z"),
        "ended_at": now.isoformat().replace("+00:00", "Z"),  # default would be +1 week
        "first": min(limit, 100),
    }
    clips = []
    while len(clips) < limit:
        data = helix_get("clips", params)
        clips.extend(data["data"])
        cursor = data.get("pagination", {}).get("cursor")
        if not cursor or not data["data"]:
            break
        params["after"] = cursor
    return clips[:limit]


# Returns a clip record formatted for saving to the database.
def normalize_twitch_clip(clip: dict) -> dict:
    """Helix clip -> a row for save_clips()."""
    return {
        "source": "twitch",
        "source_id": clip["id"],
        "streamer": clip["broadcaster_name"],
        "title": clip["title"],
        "url": clip["url"],
        "views": clip["view_count"],
        "created_at": clip["created_at"],  # ISO string; Postgres parses it
        "duration_s": clip["duration"],
        "raw": clip,
    }


# ---- trend signals -------------------------------------------------------

# Returns Twitch categories ranked by how many people are watching them live.
def get_top_games(limit: int = 20) -> list[dict]:
    """Categories with the most live viewers right now (id, name, box_art_url)."""
    return helix_get("games/top", {"first": min(limit, 100)})["data"]


# Returns live streams ranked by current viewer count within the chosen filters.
def get_top_streams(limit: int = 20, game_id: str | None = None,
                    language: str | None = "en") -> list[dict]:
    """Live streams sorted by viewer_count (desc). Who's hot right now."""
    params = {"first": min(limit, 100)}
    if game_id:
        params["game_id"] = game_id
    if language:
        params["language"] = language
    return helix_get("streams", params)["data"]


if __name__ == "__main__":
    for c in fetch_twitch_clips("kaicenat", since_hours=48, limit=10):
        print(c["created_at"], c["view_count"], f'{c["duration"]}s', c["title"])
    print("--- top streams")
    for s in get_top_streams(limit=5):
        print(s["viewer_count"], s["user_login"], s["game_name"], "|", s["title"])

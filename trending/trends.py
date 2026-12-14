"""Trending-topic signals: what people care about right now.

Each fetcher returns the source's own shape; get_trending_topics() flattens
everything into one list of {source, topic, score, url, detail} dicts, which
is the shape you'll want to hand to an LLM (small, uniform, no noise).

Sources (all $0):
- Google Trends "Trending now" RSS   -> no key
- YouTube most-popular chart          -> YOUTUBE_API_KEY (1 quota unit/call)
- Twitch top live streams             -> TWITCH_CLIENT_ID/SECRET
- Reddit r/LivestreamFail + r/popular -> no key (home IP only)
TikTok has no free official trends API (Creative Center is scrape-only), so
it's left out on purpose.
"""
import xml.etree.ElementTree as ET

import requests

from clipbot.tools.media_fetchers import reddit
from clipbot.tools.media_fetchers import twitch
from clipbot.tools.media_fetchers.youtube import yt_get

TIMEOUT = 10  # seconds
GOOGLE_TRENDS_RSS = "https://trends.google.com/trending/rss"

# YouTube category ids worth watching for streamer content
YT_GAMING, YT_ENTERTAINMENT, YT_PEOPLE_BLOGS = "20", "24", "22"


def _local(tag: str) -> str:
    """'{http://...}approx_traffic' -> 'approx_traffic' (ignore XML namespaces)."""
    return tag.rsplit("}", 1)[-1]


def fetch_google_trends(geo: str = "US") -> list[dict]:
    """Today's trending searches: [{topic, approx_traffic, pub_date, news:[...]}]."""
    resp = requests.get(GOOGLE_TRENDS_RSS, params={"geo": geo}, timeout=TIMEOUT)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)

    trends = []
    for item in root.iter("item"):
        entry = {"topic": None, "approx_traffic": None, "pub_date": None, "news": []}
        for child in item:
            name = _local(child.tag)
            if name == "title":
                entry["topic"] = child.text
            elif name == "approx_traffic":
                entry["approx_traffic"] = child.text  # like "200+" or "50K+"
            elif name == "pubDate":
                entry["pub_date"] = child.text
            elif name == "news_item":
                news = {_local(n.tag).removeprefix("news_item_"): n.text for n in child}
                entry["news"].append(news)  # keys: title, url, source, picture
        trends.append(entry)
    return trends


def traffic_to_int(text: str | None) -> int:
    """'50K+' -> 50000, '2M+' -> 2000000, '200+' -> 200."""
    if not text:
        return 0
    t = text.replace("+", "").replace(",", "").strip().upper()
    mult = {"K": 1_000, "M": 1_000_000}.get(t[-1:], 1)
    return int(float(t.rstrip("KM")) * mult)


def fetch_youtube_popular(region: str = "US", category_id: str | None = YT_GAMING,
                          limit: int = 50) -> list[dict]:
    """YouTube's 'most popular' chart (videos.list chart=mostPopular).
    The Trending *page* was retired in 2025; this API chart is still documented."""
    params = {"part": "snippet,statistics", "chart": "mostPopular",
              "regionCode": region, "maxResults": min(limit, 50)}
    if category_id:
        params["videoCategoryId"] = category_id
    return yt_get("videos", params)["items"]


def get_trending_topics(geo: str = "US", per_source: int = 15) -> list[dict]:
    """One flat list across every source. A failing source is skipped, not fatal,
    so one dead API doesn't kill the whole run."""
    topics: list[dict] = []

    def safe(name, fn):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - log and keep going
            print(f"[trends] {name} failed: {exc}")

    def google():
        for t in fetch_google_trends(geo)[:per_source]:
            first = t["news"][0] if t["news"] else {}
            topics.append({"source": "google_trends", "topic": t["topic"],
                           "score": traffic_to_int(t["approx_traffic"]),
                           "url": first.get("url"), "detail": first.get("title")})

    def youtube():
        for v in fetch_youtube_popular(geo, limit=per_source):
            topics.append({"source": "youtube_popular", "topic": v["snippet"]["title"],
                           "score": int(v["statistics"].get("viewCount", 0)),
                           "url": f"https://www.youtube.com/watch?v={v['id']}",
                           "detail": v["snippet"]["channelTitle"]})

    def twitch_live():
        for s in twitch.get_top_streams(limit=per_source):
            topics.append({"source": "twitch_live", "topic": s["user_name"],
                           "score": s["viewer_count"],
                           "url": f"https://www.twitch.tv/{s['user_login']}",
                           "detail": f"{s['game_name']} | {s['title']}"})

    def reddit_lsf():
        for p in reddit.fetch_subreddit_posts("LivestreamFail", "hot", limit=per_source):
            topics.append({"source": "reddit_lsf", "topic": p["title"],
                           "score": p.get("score", 0),
                           "url": "https://www.reddit.com" + p["permalink"],
                           "detail": p.get("link_flair_text")})

    for name, fn in [("google", google), ("youtube", youtube),
                     ("twitch", twitch_live), ("reddit", reddit_lsf)]:
        safe(name, fn)
    return topics


if __name__ == "__main__":
    for t in get_trending_topics(per_source=5):
        print(f'{t["source"]:16} {t["score"]:>10}  {t["topic"]}  ({t["detail"]})')

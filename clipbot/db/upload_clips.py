import psycopg
from psycopg.types.json import Jsonb
from dotenv import load_dotenv
import os


load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

def save_clips(conn, rows: list[dict]) -> None:

    sql = """
    INSERT INTO clips (source, source_id, streamer, title, url, views, created_at, duration_s, raw)
    VALUES (%(source)s, %(source_id)s, %(streamer)s, %(title)s, %(url)s, %(views)s, %(created_at)s, %(duration_s)s,%(raw)s)
    ON CONFLICT (source, source_id) DO UPDATE SET views = EXCLUDED.views, fetched_at = now()
    """

    prepared = [{**r, "raw": Jsonb(r["raw"])} for r in rows]

    with conn.cursor() as cur:

        cur.executemany(sql, prepared)

    conn.commit()
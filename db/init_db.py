from dotenv import load_dotenv
from pathlib import Path
import os
import psycopg

load_dotenv()

DB_URL = os.getenv("DATABASE_URL")

with psycopg.connect(DB_URL) as conn:

    conn.execute(Path("db/schema.sql").read_text())
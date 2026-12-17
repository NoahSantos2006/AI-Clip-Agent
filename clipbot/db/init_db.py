from dotenv import load_dotenv
from pathlib import Path
import os
import psycopg

load_dotenv()

DB_URL = os.getenv("DATABASE_URL")

with psycopg.connect(DB_URL) as conn:

    conn.execute(Path(__file__).with_name("schema.sql").read_text())
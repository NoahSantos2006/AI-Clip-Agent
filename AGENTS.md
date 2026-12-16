# AI Clip Agent

## Work with Noah

- Learning AI engineering and analytics engineering is part of the goal. Explain the concept briefly, give a small spec and hints, then review Noah's attempt. Keep answers concise and flag token waste.
- Noah writes tool names, descriptions, JSON schemas, the registry, LangGraph state/nodes/graph, prompts, evals and dbt models. Coach on these unless he explicitly asks for implementation.
- Agents can implement plumbing such as API clients, database boilerplate, yt-dlp and ffmpeg helpers. For each file written, give a three-line summary and ask Noah to explain the design back.
- Budget is $0. Use local models and free API tiers only. Keep secrets in ignored `.env`. Keep personal machine details and Obsidian notes out of this public repo.

## Product and design

Find trending streamer moments and queue roughly 30-second vertical clips with captions and hashtags in `ready/`. A human must approve every post. Posting is manual by default.

- Planned flow: YouTube, Twitch and Google Trends RSS → yt-dlp → Postgres deduplication by (source, source_id) → faster-whisper word timestamps → LLM moment selection and JSON edit plan → ffmpeg via FastMCP (1080×1920, blurred background, burned-in ASS subtitles) → LLM caption → review queue. Reddit is shelved. Skip Apify.
- Use one LangGraph orchestrator. Separate plain Python tools, model-facing schemas and orchestration. Use the LLM for judgment. Never import practice code into clipbot. Migrate incrementally and test tools without an LLM.
- Windows PowerShell, Python 3.13 in .venv. LM Studio at http://localhost:1234/v1. Prefer models fitting 16 GB VRAM. Use the exact model ID `openai/gpt-oss-20b` to avoid duplicate loads. Confirm local configuration before running.
- Analytics roadmap: dbt Core on Postgres (stg_clips → fct_clip_candidates), then Snowflake trial for interview prep.

## Starting point (2026-12-15, 4af54f6)

Recheck the working tree before relying on this snapshot.

- Next exercise in `practice/tool_loop.py`: replace first-call-only handling with a loop over all calls each round. Compare abc123 and xyz789, handle unknown names and malformed JSON, then add a second tool. Next compare ChatOpenAI.bind_tools, extract the registry and evaluate ten prompts for valid JSON rate and tokens/sec.
- Fetchers and DB code moved under `clipbot/`. Trends logic still lives in `trending/trends.py`. The package trending, registry, agent, config and LLM modules and root main.py are placeholders.
- Check `clipbot/db/init_db.py` before running. It reads the old relative path `db/schema.sql` and connects on import. The schema now lives beside the script. Verify DATABASE_URL before database work.

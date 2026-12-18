RESEARCHER_SYSTEM_PROMPT = """
    Select up to 8 source videos or clips for roughly 30-second vertical edits.

    The user message contains JSON with two groups of candidates, youtube and twitch.
    Look for a strong hook, a clear payoff, and a moment that makes sense with little
    setup. Use views and comments as supporting signals.

    Choose only candidates from the input. Copy each title and URL exactly as given.
    Skip candidates without a URL. Leave timestamp selection to the transcript step.
    Make sure the duration of the length of the video you choose is max 60 minutes long

    Return only a JSON object with a "candidates" list. Each item must have:
    - "source": "youtube" or "twitch"
    - "title": the title from the input
    - "url": the URL from the input
    - "reason": An array of 3 short strings, with one complete sentence per item. 
                Describe what the supplied metadata suggests, why the candidate is worth checking,
                and explain what the clip is about

    If no candidates are suitable, return {"candidates": []}.
"""

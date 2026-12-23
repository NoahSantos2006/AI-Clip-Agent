RESEARCHER_SYSTEM_PROMPT = """
    Select up to 8 source videos or clips for roughly 60-second vertical edits.

    The user message contains JSON with two groups of candidates, youtube and twitch,
    and a list of already attempted urls. If you find a candidate, make sure that
    cnadidate's url isn't in the already attempted list so we don't try that url again.
    Look for a strong hook, a clear payoff, and a moment that makes sense with little
    setup. Use views and comments as supporting signals.

    Choose only candidates from the input. Copy each title and URL exactly as given.
    Skip candidates without a URL. Leave timestamp selection to the transcript step.

    For each pick, give 3 short reasons: what the metadata suggests, why it's worth checking, 
    and what the clip is about
"""

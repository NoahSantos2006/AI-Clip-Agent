from pathlib import Path

# DIRECTORIES
PROJECT_ROOT: Path  = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR: Path  = PROJECT_ROOT / "downloads"
RENDER_DIR: Path    = PROJECT_ROOT / "render"

# VALUES
FUZZ_PARTIAL_THRESHOLD: int = 70

# CHANNELS FOR MEDIA FETCHERS
YoutubeAllowDict = {
    "UCoGIPQ7M4NWai7LRgRhaSOg": "NotYourAverageFlight",
    "UC7RNjS5nGShmMSuMcVgUyjQ": "Marlon",
    "UCWsDFcIhY2DBi3GB5uykGXA": "IShowSpeed",
    "UCLldJScHWCtsFlfanYXS8nQ": "Stable Ronaldo",
    "UCjiXtODGCCulmhwypZAWSag": "Jynxi",
    "UCvCfpQXRXdJdL07pzTIA6Cw": "Kai Cenat",
    "UCQDZ2iQNBgu5NPHyuki7MfA": "LosPlug"
}

TwitchAllowDict = {
    "flight23white": "NotYourAverageFlight",
    "marlon": "Marlon",
    "ishowspeed": "IShowSpeed",
    "stableronaldo": "Stable Ronaldo",
    "jynxzi": "Jynxzi",
    "kaicenat": "Kai Cenat",
    "lospollostv": "LosPollosTV",
}

# STATUS CODES FOR MEDIA FETCHERS + 
RETRYABLE_STATUS_CODES = {
    408,  # Request Timeout
    429,  # Too Many Requests (rate limited)
    500,  # Internal Server Error
    502,  # Bad Gateway
    503,  # Service Unavailable
    504,  # Gateway Timeout
}
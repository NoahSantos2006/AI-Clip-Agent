from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent   # config.py is one level down
DOWNLOAD_DIR = PROJECT_ROOT / "downloads"
RENDER_DIR = PROJECT_ROOT / "render"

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

RETRYABLE_STATUS_CODES = {
    408,  # Request Timeout
    429,  # Too Many Requests (rate limited)
    500,  # Internal Server Error
    502,  # Bad Gateway
    503,  # Service Unavailable
    504,  # Gateway Timeout
}
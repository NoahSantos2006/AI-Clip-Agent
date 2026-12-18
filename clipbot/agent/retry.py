import requests
from requests import HTTPError
import logging
logger = logging.getLogger(__name__)
from pathlib import Path

# CONFIG
from clipbot.config import RETRYABLE_STATUS_CODES

# LANGGRAPH
from langgraph.types import RetryPolicy

def should_retry(exc: Exception) -> bool:

    if isinstance(exc, requests.HTTPError):                                 # server did answer, but with an error code [raise_for_status()]

        status_code = exc.response.status_code
        url = exc.response.url
        if status_code in RETRYABLE_STATUS_CODES:
            logger.warning("retrying: HTTP %s from %s", status_code, url)
            return True
        logger.error("giving up: HTTP %s from %s", status_code, url)
        return False   
    
    elif isinstance(exc, (requests.Timeout, requests.ConnectionError)):

        exc_name = type(exc).__name__
        logger.warning("retrying: %s: %s", exc_name, exc)
        return True

    else:

        exc_name = type(exc).__name__
        logger.error("giving up: %s: %s", exc_name, exc)
        return False                                                        # Unknown error

media_fetch_retry = RetryPolicy(max_attempts=4, retry_on=should_retry)
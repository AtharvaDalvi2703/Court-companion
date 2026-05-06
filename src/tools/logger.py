import logging
import time
import os
from pathlib import Path
from functools import wraps

# Ensure logs directory exists
LOG_DIR = Path(__file__).parent.parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Configure file logger
logger = logging.getLogger("court_companion")
logger.setLevel(logging.INFO)

# File handler
file_handler = logging.FileHandler(LOG_DIR / "run.log", encoding="utf-8")
file_handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
logger.addHandler(file_handler)

# Avoid duplicate handlers on re-import
if len(logger.handlers) > 1:
    logger.handlers = [file_handler]


def log_node_call(node_name: str, input_summary: str, output_summary: str, latency_ms: float):
    """Log a node call with timing info."""
    logger.info(
        f"NODE={node_name} | LATENCY={latency_ms:.0f}ms | INPUT={input_summary[:200]} | OUTPUT={output_summary[:200]}"
    )


def call_with_retry(fn, max_retries=1, backoff_seconds=2):
    """Call a function with retry on failure. Returns the result or raises the last exception."""
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as e:
            last_error = e
            logger.warning(f"RETRY attempt={attempt+1}/{max_retries+1} | ERROR={e}")
            if attempt < max_retries:
                time.sleep(backoff_seconds)
    raise last_error

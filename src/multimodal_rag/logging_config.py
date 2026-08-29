import logging
import sys
import time
from contextlib import contextmanager

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if root.handlers:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt="%H:%M:%S"))
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("chromadb").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


@contextmanager
def log_step(logger: logging.Logger, label: str, **details):
    extra = " | ".join(f"{key}={value}" for key, value in details.items() if value is not None)
    prefix = f"{label} ({extra})" if extra else label
    logger.info("START %s", prefix)
    started = time.perf_counter()
    try:
        yield
    except Exception:
        elapsed = time.perf_counter() - started
        logger.exception("FAIL  %s | %.2fs", prefix, elapsed)
        raise
    else:
        elapsed = time.perf_counter() - started
        logger.info("DONE  %s | %.2fs", prefix, elapsed)

import logging
import os
import sys


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File handler (only if /app/logs exists, i.e. inside container, or logs/ exists locally)
    log_candidates = ["/app/logs/app.log", os.path.join(os.path.dirname(__file__), "..", "..", "logs", "app.log")]
    for log_path in log_candidates:
        log_dir = os.path.dirname(log_path)
        if os.path.isdir(log_dir):
            try:
                fh = logging.FileHandler(log_path)
                fh.setLevel(logging.DEBUG)
                fh.setFormatter(fmt)
                logger.addHandler(fh)
                break
            except (PermissionError, OSError):
                continue

    return logger

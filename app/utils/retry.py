import functools
import time

from core.logger import get_logger

logger = get_logger(__name__)


def retry(max_attempts: int = 3, delay: float = 5.0, backoff: float = 2.0, exceptions: tuple = (Exception,)):
    """
    Exponential-backoff retry decorator.

    Args:
        max_attempts: Maximum number of attempts (including the first call).
        delay: Initial delay in seconds between attempts.
        backoff: Multiplier applied to delay after each failure.
        exceptions: Tuple of exception types that trigger a retry.
    """
    def decorator(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            current_delay = delay
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except exceptions as exc:
                    if attempt == max_attempts:
                        logger.error(
                            "%s failed after %d attempts: %s",
                            fn.__qualname__, max_attempts, exc,
                        )
                        raise
                    logger.warning(
                        "%s attempt %d/%d failed: %s — retrying in %.1fs",
                        fn.__qualname__, attempt, max_attempts, exc, current_delay,
                    )
                    time.sleep(current_delay)
                    current_delay *= backoff
        return wrapper
    return decorator

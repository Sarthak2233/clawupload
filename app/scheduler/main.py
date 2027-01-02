import signal
import sys
import time

from core.logger import get_logger
from scheduler.scheduler import studio_scheduler

logger = get_logger(__name__)

_RUNNING = True
POLL_INTERVAL_SECONDS = 15


def handle_sigterm(signum, frame):
    global _RUNNING
    logger.info("Termination signal received. Shutting down scheduler...")
    _RUNNING = False
    studio_scheduler.stop()
    sys.exit(0)


def main():
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    logger.info("Starting Studio Scheduler control loop (poll=%ss)...", POLL_INTERVAL_SECONDS)
    studio_scheduler.start()
    try:
        while _RUNNING:
            time.sleep(POLL_INTERVAL_SECONDS)
            try:
                studio_scheduler.sync_from_state()
            except Exception as exc:
                logger.error("Scheduler sync error: %s", exc)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        studio_scheduler.stop()


if __name__ == "__main__":
    main()

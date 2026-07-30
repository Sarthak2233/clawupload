import time
import signal
import sys
from scheduler.scheduler import studio_scheduler
from core.logger import get_logger

logger = get_logger(__name__)

def handle_sigterm(signum, frame):
    logger.info("Termination signal received. Shutting down scheduler...")
    studio_scheduler.stop()
    sys.exit(0)

def main():
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    
    logger.info("Starting Studio Scheduler background process...")
    
    # Try to start the scheduler
    if studio_scheduler.start():
        try:
            # Keep the main thread alive
            while True:
                time.sleep(10)
        except (KeyboardInterrupt, SystemExit):
            studio_scheduler.stop()
    else:
        logger.error("Failed to start scheduler. Ensure it is enabled in StudioState.")
        # Wait a bit before exiting to avoid rapid restart loops in docker
        time.sleep(30)
        sys.exit(1)

if __name__ == "__main__":
    main()

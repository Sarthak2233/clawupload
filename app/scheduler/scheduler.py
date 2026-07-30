import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from core.config import get_shorts_playlists
from core.state import state
from services.queue.tasks import run_shorts_pipeline_task
from core.logger import get_logger

logger = get_logger(__name__)

class StudioScheduler:
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self._jobs = {}

    def start(self):
        """Start the scheduler and load jobs from config."""
        if not state.get("scheduler.enabled", False):
            logger.warning("Scheduler is disabled in StudioState. Not starting.")
            return False

        if self.scheduler.running:
            logger.info("Scheduler is already running.")
            return True

        self._load_jobs()
        self.scheduler.start()
        logger.info("Studio Scheduler started.")
        return True

    def stop(self):
        """Stop the scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Studio Scheduler stopped.")
        return True

    def _load_jobs(self):
        """Load Shorts jobs based on playlists.yaml and state overrides."""
        # Clear existing jobs if any
        self.scheduler.remove_all_jobs()
        
        shorts_playlists = get_shorts_playlists()
        for playlist in shorts_playlists:
            name = playlist.get("name")
            domain = playlist.get("domain")
            schedule = playlist.get("schedule")
            
            if not schedule:
                logger.debug("No schedule for playlist '%s', skipping scheduler entry.", name)
                continue

            # Only Shorts are automated as per user directive
            job = self.scheduler.add_job(
                run_shorts_pipeline_task.delay,
                trigger=CronTrigger.from_crontab(schedule),
                args=[domain],
                id=f"shorts_{name}",
                name=f"Shorts: {name}",
                misfire_grace_time=600
            )
            logger.info("Scheduled Shorts: '%s' (domain=%s) -> %s", name, domain, schedule)

    def get_status(self):
        """Return status information for the scheduler."""
        return {
            "running": self.scheduler.running,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": str(job.next_run_time) if job.next_run_time else "None",
                    "trigger": str(job.trigger)
                }
                for job in self.scheduler.get_jobs()
            ]
        }

# Singleton instance
studio_scheduler = StudioScheduler()

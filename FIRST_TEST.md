Viewed README.md:1-206
Listed directory docs
Viewed OPERATIONS_MANUAL.md:1-202

To test the ClawUpload application and the final video output upload configuration, follow this lifecycle guide:

### 1. Pre-Run Keys and Services Verification
Verify if your external credentials, files, and background connections are operating properly:
- **Interactive Setup Check**: Run the setup wizard to ensure that the OpenRouter API key, YouTube OAuth authentication layer, and music/voice assets are validated:
  ```bash
  ./run.sh setup
  ```
- **Studio Status Check**: Run the CLI dashboard to check service connections (Redis, XTTS):
  ```bash
  ./run.sh status
  ```
- **Harness Verification**: Run the three-layer verification gate to ensure all architectural rules and compliance parameters compile:
  ```bash
  bash harness/verify.sh
  ```

---

### 2. Triggering Manual Pipeline Runs (First Video Test)
Execute manual pipeline runs before turning on autonomous scheduler loops.

- **Shorts Pipeline (RSS-Driven)**:
  Run a manually triggered Shorts pipeline for a specific content domain:
  ```bash
  ./run.sh run --pipeline shorts --domain techy
  ```
- **Long-Form Documentary Pipeline (Directed Mode)**:
  Run a manual widescreen pipeline with a prompt override to control the script generator:
  ```bash
  ./run.sh run --pipeline long --niche philosophy --prompt-override "Explain the ship of Theseus paradox in a quick 1-minute script."
  ```
- **Testing with Speech Voice Cloning (XTTS)**:
  Ensure speaker reference WAV audio is present in the `voices/` directory, then start the run flag with the TTS profile:
  ```bash
  ./run.sh --with-tts run --pipeline shorts --domain space
  ```

---

### 3. Testing Autonomous Mode (Shorts Farmer Scheduler)
Test background automated jobs queuing:
1. **Start the Stack**: Spin up redis, background task worker, and schedule containers:
   ```bash
   docker compose up -d
   ```
2. **Enable Scheduler**: Turn on automation triggers:
   ```bash
   ./run.sh scheduler enable
   ```
3. **Inspect the Queue**: Check when the next RSS scrape and video uploads are scheduled:
   ```bash
   ./run.sh scheduler status
   ```

---

### 4. Reviewing Output Logs & Cached Media
On success, you can review generated video composite files and transcripts:
- Completed video files: `output/shorts/` and `output/long/`
- Render logs: `logs/app.log`
- Synthesized voice segment caching: `output/voice_cache/`
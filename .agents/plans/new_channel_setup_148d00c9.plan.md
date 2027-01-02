---
name: New channel setup
overview: Keep the current .env, client_secrets.json, and youtube_token_CHANNEL files working, and add a new-setup path that names a channel, uploads that account’s client_secrets.json, mints a YouTube token, and stores everything in one per-channel folder. Switching channels loads that folder’s credentials.
todos:
  - id: channel-folder-store
    content: Store each channel's client file, token, and OpenRouter key under output/channels/<CHANNEL>/ while still reading current .env and root files
    status: completed
  - id: new-setup-api
    content: Add create-channel API and mint/save tokens into the new channel folder
    status: completed
  - id: new-setup-ui
    content: "Add New channel setup UI: name, upload client_secrets.json, Connect YouTube, then select the new channel"
    status: completed
  - id: switch-loads-folder
    content: Make channel switching load only that channel folder's credentials
    status: completed
  - id: verify-both-setups
    content: Test current and new setup, run harness/verify.sh, rebuild the PWA, and verify in the browser
    status: completed
isProject: false
---

# Current and new channel setup

## Goal

Support both setups without breaking `TOPICSDIGEST`:

- **Current setup:** `.env` keys, project-root `client_secrets.json`, and `youtube_token_<CHANNEL>.json` keep working.
- **New setup:** type a channel name, upload that Google account’s `client_secrets.json`, mint the YouTube token, and create the channel.
- **Switching channels** loads that channel’s client file, token, and OpenRouter key.

Each Google account can have its own client file. Each channel gets its own token.

## Organized folder

Store new and migrated channel files under one gitignored folder:

```text
output/channels/<CHANNEL>/
  client_secrets.json
  youtube_token.json
  openrouter.key
```

[`app/services/storage/channel_credentials.py`](app/services/storage/channel_credentials.py) becomes the reader/writer for this folder. [`output/channel_credentials.json`](output/channel_credentials.json) can remain as an index, but the files on disk are the manageable copy.

On read, keep the current fallback order so the live setup still works:

1. `output/channels/<CHANNEL>/`
2. `.env` (`YOUTUBE_ACCESS_TOKEN_JSON_<CHANNEL>`, `OPENROUTER_API_KEY`)
3. project-root `youtube_token_<CHANNEL>.json`
4. project-root `client_secrets.json`

When a current-setup channel is used or reconnected, copy its resolved client file and token into `output/channels/<CHANNEL>/` so later management uses one folder. Do not delete the existing `.env` or root files.

## New setup flow

Add a **New channel** panel on Setup and Secrets.

1. Type the channel name, for example `KIDS`.
2. Upload that account’s `client_secrets.json`. Save it to `output/channels/KIDS/client_secrets.json`.
3. Connect YouTube with that client file, using the existing login and paste-back code flow in [`app/services/youtube/oauth_connect.py`](app/services/youtube/oauth_connect.py).
4. Save the minted token to `output/channels/KIDS/youtube_token.json` and also write `youtube_token_KIDS.json` so the current uploader path still works.
5. Create `topics/shorts_KIDS.txt` if it does not exist.
6. Add `KIDS` to the header picker and select it.

The existing selected-channel panel stays for reconnecting or replacing credentials on a channel that already exists.

## Channel switch

Selecting a channel in the header already calls `PUT /v1/channels/active`. That path will load `output/channels/<CHANNEL>/` first, then the current fallbacks, and apply only that channel’s OpenRouter key and YouTube token.

A run for `KIDS` must not use `TOPICSDIGEST` credentials.

## API

Keep the current channel credential endpoints, and add:

- `POST /v1/channels` with `{ "channel": "KIDS" }` to create the folder and empty topics file
- existing `PUT /v1/channels/{channel}/oauth-client`
- existing `POST /v1/channels/{channel}/youtube/connect` and `/complete`
- `GET /v1/channels` includes channels found in `output/channels/`

GET responses stay redacted.

## Tests and verification

TDD first:

- Current `TOPICSDIGEST` still resolves from `.env` / root token / root client file
- New setup creates `output/channels/KIDS/` and does not overwrite `TOPICSDIGEST`
- Switching to `KIDS` loads KIDS credentials only
- Minted token is saved in the channel folder
- GET never returns raw secrets

Then `bash harness/verify.sh`, rebuild the PWA, and check current Setup, new channel setup, and channel switch in the browser.

## Out of scope

- Creating the Google Cloud OAuth client
- Using the YouTube API key as login
- Changing Shorts or Long generation pipelines

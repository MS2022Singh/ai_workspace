# Real AI generation backends (Layer 2)

The workspace generates **images, video and audio locally by default** using
built-in procedural generators — fully offline, no cost, nothing leaves the
device. Each studio also has an **Engine** selector to switch to a *real* AI
backend when you have one running. This is opt-in and permission-gated.

## How routing works

For each medium the engine can be:

- **Procedural** (default): the built-in local generator. Always works offline.
- **AI server**: an external HTTP endpoint you configure.

An endpoint on `127.0.0.1` / `localhost` is treated as **local** — free,
private, and reachable without any permission. An endpoint on any **other
host** is **external**: it stays blocked until you turn on **Network
permission** in Permission Policy *and* provide an API key (see below).

If the AI backend is unreachable, blocked, or errors, generation **falls back
to the procedural generator** with a note — it never dead-ends.

Use the **Test** button next to each engine's Save to confirm the endpoint is
reachable before generating.

## Images — Automatic1111 / ComfyUI

The image adapter speaks the Automatic1111 WebUI API
(`POST /sdapi/v1/txt2img`). Most self-hosted Stable Diffusion servers expose
this (A1111, Forge, and ComfyUI via the `sd-webui`-compatible API).

1. Install and launch a server, e.g. Automatic1111, with the API enabled:
   `./webui.sh --api` (or `webui-user.bat` with `--api` in `COMMANDLINE_ARGS`).
   It listens on `http://127.0.0.1:7860` by default.
2. In **Image Studio → Engine**, choose **AI server**, set the URL to
   `http://127.0.0.1:7860`, and **Save**.
3. Click **Test** — it should report the SD models it has loaded.
4. Generate. Output now comes from your Stable Diffusion model.

## Video — text-to-video server

The video adapter POSTs `{prompt, seconds, fps}` to your endpoint's path
(default `/generate`) and accepts a reply carrying a base64 `video` / `data`
field or a `url`. Point it at a local text-to-video server that follows that
shape. Until then, procedural looping clips are produced locally via ffmpeg.

## Audio — text-to-audio / MusicGen server

The audio adapter POSTs `{prompt, seconds}` and accepts a base64 `audio` /
`data` field (wav or mp3) or a `url`. Point it at a local MusicGen/AudioCraft
server exposing that shape. Until then, a procedural synth track is produced
locally.

## API keys (external endpoints only)

Keys are **never stored in the repo**. For an external endpoint, set the key
as an environment variable before launching the app:

- Image: `AIWS_IMAGE_KEY`
- Video: `AIWS_VIDEO_KEY`
- Audio: `AIWS_AUDIO_KEY`

The adapter sends it as `Authorization: Bearer <key>` by default (the header
and prefix are configurable in the backend JSON). A local `127.0.0.1` server
needs no key.

## Where settings live

Per-medium backend settings are stored in `image_backend.json`,
`video_backend.json`, `audio_backend.json` at the project root. These are
**git-ignored** (machine-specific); the repo ships with the procedural default.
Nothing paid or external is contacted unless you configure it.

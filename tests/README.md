# Local Playwright compatibility slice

This directory contains the first executable, local-only compatibility runner. It is intentionally evidence-oriented: each browser project gets its own machine-readable result, independent FFprobe validation, and a separate network-boundary summary.

## Boundary

The runner covers:

- Chromium, Firefox, and Playwright WebKit;
- English video-cutter page smoke;
- WebCodecs capability observations for H.264, AAC, and Opus;
- a synthetic 3.25–9.75 second trim from `marked.mp4`;
- independent FFprobe metadata, duration, dimensions, codec, and marker checks;
- WebM/Opus conversion with independent FFprobe validation, including the explicit no-audio fallback when the browser cannot encode AAC;
- request classification for local static requests, upload-like requests, external origins, and WebSockets.

A Playwright WebKit result is **not** a native Safari result. The runner does not claim iPhone/iPad/Android support, maximum file size, performance ranking, or support for all codecs.

## Prerequisites

- Python Playwright;
- installed Playwright Chromium, Firefox, and WebKit browser binaries;
- `ffmpeg` and `ffprobe` on `PATH`;
- the static site build at `C:/project/LocalVideo/project/production`;
- generated fixtures at `C:/project/LocalVideo/project/qa/fixtures`.

The fixture generator is the existing project file:

```text
C:/project/LocalVideo/project/qa/fixtures.py
```

If the fixtures do not exist, generate them outside this repository:

```text
python C:/project/LocalVideo/project/qa/fixtures.py C:/project/LocalVideo/project/qa/fixtures
```

## Run locally

Run all three browser projects one at a time:

```text
python tests/run_compatibility.py
```

Run one project while diagnosing a browser-specific issue:

```text
python tests/run_compatibility.py --browsers chromium
python tests/run_compatibility.py --browsers firefox
python tests/run_compatibility.py --browsers webkit
```

The default output is written to `local-runs/`, which is ignored by Git. The main report is:

```text
local-runs/compatibility-report.json
```

Each saved export is also outside the source tree and is checked with FFprobe. The runner returns a non-zero exit code only when a browser project is an outright `fail`; a browser-specific compatibility limitation is reported as `mixed` when the trim and network evidence remains valid.

## Result interpretation

- `pass`: the recorded page, network, trim, and independent media checks passed;
- `mixed`: the tested core path or page/network boundary is valid, but a browser-specific limitation prevents the full export claim;
- `fail`: the browser project could not produce a valid report or the core evidence failed;
- `not_assessed`: a deliberately unexecuted optional path, not a universal browser claim.

In the 2026-12-11 local run, Chromium and Firefox were `pass`. Chromium completed normal WebM/Opus-to-MP4 export and FFprobe validation. Firefox reported AAC unavailable, exposed the documented no-audio fallback, and its muted MP4 passed FFprobe validation. Playwright WebKit was `mixed`: the page loaded and network checks were clean, but WebCodecs encoder APIs were absent and the trim export could not run. This must not be described as native Safari evidence. The runner also treats browser cleanup warnings as non-fatal after the browser result has been finalized; the complete rerun exited successfully with Chromium `pass`, Firefox `pass`, and WebKit `mixed`.

This first local slice does not create GitHub Actions, upload fixture media, rewrite the website guide, or replace native browser/device testing.

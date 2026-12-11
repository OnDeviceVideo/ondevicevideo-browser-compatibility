# Browser video compatibility

Evidence-first compatibility notes for browser-local video processing with WebCodecs.

This project records what was actually tested for OnDeviceVideo. It is deliberately separate from the website source. The first local Playwright runner now lives in [tests/](tests/) and does not create GitHub Actions or modify the website guide.

## Scope

The project answers four questions:

1. Can the browser load the tool and read local media?
2. Can it export a playable MP4 for the tested media and settings?
3. Does the result preserve the properties that matter for that scenario: duration, dimensions, audio tracks, and playback?
4. What limitations were observed and how can another person reproduce the measurement?

The project distinguishes three kinds of evidence:

- **Automated desktop evidence**: Chrome and Edge runs from the existing QA suite.
- **Native browser evidence**: hands-on macOS Safari and Firefox measurements.
- **Unverified scope**: scenarios that were not tested and must not be described as supported.

## Current baseline

| Browser / environment | Evidence | Result | Important boundary |
|---|---|---|---|
| Chrome on Windows 10 | Existing 16-scenario QA run; 2026-12-08 25 MB and MOV runs | Pass for recorded scenarios | Does not prove every codec or file size works |
| Edge on Windows 10 | Existing 16-scenario QA run; 2026-12-08 25 MB and MOV runs | Pass for recorded scenarios | Does not prove every codec or file size works |
| Safari 26.6.2 on macOS 26.6.2, Apple M1 Pro | Native manual report, 2026-12-02 | Pass for recorded Safari scenarios | Not a real iPhone test |
| Firefox 161.0 on macOS 26.6.2 | Native manual report, 2026-12-02 | Mixed; video paths pass, one WebM audio path is unavailable | Audio encoder availability is browser/device dependent |
| iPhone / iOS Safari | No native result in this project yet | Not assessed | Desktop Safari and Playwright WebKit cannot replace this test |
| Android hardware | No native result in this project yet | Not assessed | Desktop device emulation is not hardware validation |

## Strongest recorded facts

- Windows Chrome and Edge both completed the existing 16-scenario desktop suite.
- The desktop suite observed 592 local HTTP GET requests per browser, with zero file-upload requests, zero external requests, zero WebSocket connections, and no unhandled page errors in that run.
- After the page and engine were loaded, disconnecting the browser from the network still allowed the recorded export scenario to finish.
- A 4K 30-second input of 76,050,088 bytes was compressed to 22,933,197 bytes at 1920 x 1080 H.264/AAC in both Chrome and Edge on 2026-12-08.
- A 20-second 1080p MOV with three AAC audio tracks produced a three-track MP4 when all tracks were kept, and a one-track MP4 when only the primary track was selected. Chrome and Edge produced the same measured sizes.
- Native Safari completed the recorded MOV, HEVC, WebM, crop, trim, save, and network-observation scenarios in the macOS report.
- Native Firefox showed a clear audio-encoder-unavailable path for VP9/Opus WebM with audio. The no-audio fallback exported successfully, and the recorded 4K compression scenario passed.

## Reports

- [Compatibility matrix](reports/compatibility-matrix.md)
- [Measurement protocol](reports/measurement-protocol.md)
- [2026-12-09 evidence baseline](reports/2026-12-09-baseline.md)

## Evidence policy

Every claim in this project should include:

- browser and version;
- operating system and device when known;
- input container and codecs when relevant;
- exact measured output or an explicit pass/fail result;
- the test date;
- the limitation that prevents over-generalization.

A browser name in a table means only that the listed scenarios were tested. It does not mean that all formats, sizes, hardware, or browser versions are supported.

## Planned automation boundary

The first Playwright slice is specified in [tests/README.md](tests/README.md). It will cover small synthetic fixtures in Chromium, Firefox, and WebKit, with independent FFprobe checks and a separate network classification. The scope explicitly distinguishes Playwright WebKit from native Safari and keeps large media and real-device validation outside CI.

## Local automation

- [Local Playwright test scope and execution](tests/README.md)
- `tests/run_compatibility.py` — loopback-only runner for Chromium, Firefox, and Playwright WebKit;
- `tests/media_probe.py` — independent FFprobe and marker validation;
- `requirements.txt` — Python Playwright version range.

The generated `local-runs/` directory is intentionally ignored and is not evidence until its JSON report is reviewed. The local run reviewed on 2026-12-11 gives Chromium and Firefox `pass` for the trim/export slice and the WebM/Opus conversion path. Chromium exported normal AAC audio and passed independent FFprobe checks; Firefox exposed the documented AAC limitation, then its explicit no-audio fallback produced a valid H.264 MP4 verified by FFprobe. Playwright WebKit loaded the page and stayed within the network boundary but did not expose the WebCodecs encoder APIs needed by the export path, so it is reported as `mixed`. This is not a native Safari result.

## Not included yet

- GitHub Actions workflows;
- native iPhone or Android evidence;
- automated browser capability detection beyond the local capability snapshot;
- a claim that WebKit automation is equivalent to Safari.

This repository currently contains an evidence and documentation baseline plus the planned first automation slice.

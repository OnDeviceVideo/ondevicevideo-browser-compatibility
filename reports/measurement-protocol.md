# Measurement protocol

This document defines how a browser-local video compatibility result should be recorded in this project.

## 1. Identify the test environment

Record:

- operating system and version;
- device model and memory when available;
- browser name and exact version;
- whether the run is native, emulated, or automated;
- tested site version or page hash when available;
- test date and timezone.

Do not describe emulation as native hardware validation. Do not describe a browser family without the exact tested version when the version is known.

## 2. Identify the input

Record:

- filename or fixture identifier;
- container, video codec, audio codec, dimensions, frame rate, duration, and byte size when relevant;
- number of audio tracks for multi-track tests;
- a SHA-256 hash when the original file is retained.

Synthetic fixtures are preferred for repeatable behavior checks. Real camera files are useful for interoperability checks and must include their relevant metadata.

## 3. Record the user-visible operation

Write the exact operation in plain language, including:

- selected tool;
- selected time range, target size, aspect ratio, crop mode, or audio-track mode;
- whether the operation was continued from another result;
- whether the browser was online, offline after page load, backgrounded, or refreshed;
- whether the save action was completed.

## 4. Validate the output independently

For a successful export, check as many of these as the scenario requires:

- output file exists and can be saved;
- container and codecs;
- duration;
- dimensions and orientation;
- audio-track count and codec;
- full decode;
- playback from the saved file;
- content samples at the beginning, middle, and end for trim or timing cases;
- packet-level relationship to the source for remux or stream-copy claims.

A page message alone is not sufficient evidence for a codec, duration, track-count, or losslessness claim.

## 5. Validate network behavior separately

For a local-processing claim:

1. Clear the browser Network panel or capture a fresh HAR.
2. Load the page and record the static resource requests.
3. Select the local file and export it.
4. Check for POST, PUT, upload, multipart, WebSocket, and external-domain requests.
5. When safe and relevant, disconnect the network after the application and engine have loaded, then repeat the export.
6. Record exactly what was observed and the point at which the network was disconnected.

The phrase "no upload" must be scoped to the tested run. It does not mean that all future versions or all surrounding browser activity are network-free.

## 6. Classify the result

Use one of these result labels:

- **Pass**: all checks required by the scenario passed.
- **Fail**: the expected operation could not complete or an independent validation failed.
- **Mixed**: the browser passed some related paths but exposed a tested limitation.
- **Not assessed**: no valid evidence exists for the scenario.

For every failure, preserve the visible message, error code if any, browser version, input metadata, and whether a documented fallback succeeded.

## 7. Write the limitation next to the result

Every matrix row must state its boundary. Examples:

- a desktop Safari result is not an iPhone result;
- Playwright WebKit is not native Safari;
- one 4K fixture does not define maximum supported size;
- a Firefox encoder limitation may depend on the device and installed codecs;
- a successful page load does not prove that every media format can be exported.

## 8. Minimum report template

```text
Test date:
Environment:
Execution type: native | emulated | automated
Browser and version:
Input:
Operation:
Expected result:
Observed result:
Independent validation:
Network observation:
Result: Pass | Fail | Mixed | Not assessed
Limitation:
Evidence files:
```

## 9. Evidence provenance for this baseline

The first baseline is assembled from existing local project records. The source records remain authoritative for detailed reproduction:

- `C:/project/LocalVideo/project/qa/RESULTS.md`
- `C:/project/LocalVideo/project/geo测试数据/OnDeviceVideo-odv2-macOS-实测-20261202.md`
- `C:/project/LocalVideo/project/geo-deliverables/test-evidence/25mb-chrome-20261208-142435-672582/result.json`
- `C:/project/LocalVideo/project/geo-deliverables/test-evidence/25mb-msedge-20261208-142504-707363/result.json`
- `C:/project/LocalVideo/project/geo-deliverables/test-evidence/mov-chrome-20261208-161119-983373/result.json`
- `C:/project/LocalVideo/project/geo-deliverables/test-evidence/mov-msedge-20261208-161127-720735/result.json`

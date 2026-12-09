# Browser compatibility matrix

Status: evidence baseline assembled on 2026-12-09 (China Standard Time).

## Summary matrix

| Capability | Windows Chrome | Windows Edge | macOS Safari | macOS Firefox | Native iPhone / Android |
|---|---|---|---|---|---|
| Load the static tool over HTTPS | Pass in recorded QA run | Pass in recorded QA run | Pass in native report | Pass in native report | Not assessed here |
| Select local media and preview | Pass in recorded QA run | Pass in recorded QA run | Pass in native report | Pass in native report for recorded files | Not assessed here |
| Exact trim | Pass; 6.500 s, 1.850 s, 2.750 s, 18.000 s, and 10.000 s cases recorded | Pass; same scenario set | Pass; 10.000 s and 6.000 s cases recorded | Not recorded in the native report | Not assessed here |
| Target-size compression | Pass; 0.80 MB and 10 MB cases in desktop suite | Pass; same scenario set | Pass; 4K to 25 MB and 180 s to 50 MB recorded | Pass; recorded 4K to 25 MB case | Not assessed here |
| 4K to 25 MB evidence run | Pass; 22,933,197 bytes, 1920 x 1080 H.264/AAC | Pass; 22,933,197 bytes, 1920 x 1080 H.264/AAC | Pass; 20,512,174 bytes in the native report | Pass; 21,067,820 bytes in the native report | Not assessed here |
| Resize / crop | Pass; 9:16, 1:1, and 16:9 outputs recorded | Pass; same scenario set | Pass; 9:16 and 1:1 native cases recorded | Not recorded in the native report | Not assessed here |
| MP4 conversion | Pass for recorded VP9 WebM and H.264/AAC MP4 cases | Pass for recorded cases | Pass for recorded HEVC and WebM cases | Pass for recorded video cases; audio limitation below | Not assessed here |
| MOV with three audio tracks | Pass; 21,073,042 bytes with all 3 AAC tracks; 20,583,862 bytes with primary only | Pass; 21,073,042 bytes with all 3 AAC tracks; 20,583,862 bytes with primary only | Pass; three tracks and primary-only outputs verified | Not recorded in the native report | Not assessed here |
| Network observation | 592 local GETs; zero upload/external/WebSocket in recorded suite | 592 local GETs; zero upload/external/WebSocket in recorded suite | Safari HAR: 6 HTTPS GETs, zero POST/PUT in the recorded check | No matching native HAR in the source report | Not assessed here |
| Offline continuation after engine load | Pass in recorded desktop suite | Pass in recorded desktop suite | Not recorded in the native report | Not recorded in the native report | Not assessed here |
| WebM with VP9/Opus audio | Pass in the recorded desktop suite | Pass in the recorded desktop suite | Pass in native report | Audio encoder unavailable in the recorded case; no-audio fallback passed | Not assessed here |

## Browser-specific notes

### Chrome on Windows 10

The 2026-12-08 evidence run used Chrome `158.0.8127.108`. The 4K fixture was 30 seconds, 3840 x 2160, H.264/AAC, and 76,050,088 bytes. The output was 22,933,197 bytes, 1920 x 1080, H.264/AAC, and passed full audio/video decoding and saved playback checks.

The separate desktop QA report records a broader 16-scenario run and a mobile-device emulation supplement. The emulation results are not native phone evidence.

### Edge on Windows 10

The 2026-12-08 evidence run used Edge `158.0.4370.61`. It produced the same 22,933,197-byte result for the same 4K fixture and passed the same decode and playback checks.

The MOV evidence run used Edge `158.0.4370.61`. Both all-track and primary-only outputs passed full decode and saved playback checks.

### Safari on macOS

The native report used Safari `26.6.2` on macOS `26.6.2` with an Apple M1 Pro and 16 GiB memory. It recorded successful trim, compression, MOV, HEVC, crop, WebM, save, tab-switch, and refresh-and-retry cases.

Safari evidence is native macOS evidence. It does not establish behavior on iPhone or iPad hardware.

### Firefox on macOS

The native report used Firefox `161.0` on macOS `26.6.2`. The recorded VP9/Opus WebM case could be read and previewed, but the required audio encoder was unavailable for the default audio export. The explicit no-audio fallback succeeded, and the 4K compression case succeeded.

This is a useful compatibility result, not a reason to label Firefox as simply supported or unsupported. The correct statement is that the tested audio path depends on available browser encoders and that the product exposes a fallback for the recorded failure.

## Interpretation rules

- "Pass" means the named scenario produced the expected result and passed the checks listed in the evidence.
- "Mixed" means at least one tested path passed and at least one tested path exposed a limitation.
- "Not assessed" means there is no evidence in this baseline, not that the capability fails.
- Native browser results take precedence over desktop emulation when the question is about a real device.
- A single fixture result must not be generalized to all user media.

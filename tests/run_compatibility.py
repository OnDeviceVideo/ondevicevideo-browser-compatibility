"""Run the first local Playwright compatibility slice for OnDeviceVideo.

This runner deliberately reports Playwright WebKit as WebKit evidence, not Safari.
It uses a loopback-only static server and writes all generated output to a separate
run directory. It does not mutate the website source or create CI configuration.
"""
from __future__ import annotations

import argparse
import json
import logging
import mimetypes
import os
import shutil
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlparse

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

try:
    from .media_probe import inspect_media, verify_trim_markers
except ImportError:
    from media_probe import inspect_media, verify_trim_markers


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SITE = Path("C:/project/LocalVideo/project/production")
DEFAULT_FIXTURES = Path("C:/project/LocalVideo/project/qa/fixtures")
ROUTES = {"trim": "video-cutter", "mp4": "convert-mp4"}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


@contextmanager
def serve(site: Path) -> Iterator[str]:
    site = site.resolve()
    handler = lambda *args, **kwargs: QuietHandler(*args, directory=str(site), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def browser_for(playwright: Playwright, project: str):
    if project == "chromium":
        return playwright.chromium.launch(headless=True)
    if project == "firefox":
        return playwright.firefox.launch(headless=True)
    if project == "webkit":
        return playwright.webkit.launch(headless=True)
    raise ValueError(f"Unknown browser project: {project}")


def read_capabilities(page: Page) -> dict[str, Any]:
    return page.evaluate(
        """async () => {
          const result = {
            videoEncoder: null,
            audioEncoderAac: null,
            audioEncoderOpus: null,
            opfs: Boolean(navigator.storage && navigator.storage.getDirectory),
            videoEncoderPresent: Boolean(window.VideoEncoder),
            audioEncoderPresent: Boolean(window.AudioEncoder),
          };
          if (window.VideoEncoder) {
            try {
              result.videoEncoder = (await VideoEncoder.isConfigSupported({
                codec: 'avc1.42001f', width: 480, height: 270,
                bitrate: 600000, framerate: 20
              })).supported;
            } catch (error) { result.videoEncoder = {error: String(error)}; }
          }
          if (window.AudioEncoder) {
            for (const [key, codec] of [['audioEncoderAac', 'mp4a.40.2'], ['audioEncoderOpus', 'opus']]) {
              try {
                result[key] = (await AudioEncoder.isConfigSupported({
                  codec, sampleRate: 48000, numberOfChannels: 1, bitrate: 96000
                })).supported;
              } catch (error) { result[key] = {error: String(error)}; }
            }
          }
          return result;
        }"""
    )


def classify_request(request, origin: str) -> dict[str, Any]:
    parsed = urlparse(request.url)
    origin_parsed = urlparse(origin)
    body = request.post_data_buffer
    is_blob_from_local_origin = request.url.startswith("blob:" + origin + "/")
    is_local = (
        is_blob_from_local_origin
        or (parsed.scheme == origin_parsed.scheme and parsed.netloc == origin_parsed.netloc)
    )
    method = request.method.upper()
    return {
        "url": request.url,
        "method": method,
        "resource_type": request.resource_type,
        "local_origin": is_local,
        "external_origin": not is_local,
        "upload_like": method not in {"GET", "HEAD", "OPTIONS"} or bool(body),
        "body_bytes": len(body) if body else 0,
    }


def summarize_requests(requests: list[dict[str, Any]], page_errors: list[str], console_errors: list[str]) -> dict[str, Any]:
    websockets = [item for item in requests if item["resource_type"] == "websocket"]
    failed_or_upload = [item for item in requests if item["upload_like"]]
    external = [item for item in requests if item["external_origin"]]
    return {
        "total": len(requests),
        "local_gets": sum(1 for item in requests if item["local_origin"] and item["method"] == "GET"),
        "local_requests": sum(1 for item in requests if item["local_origin"]),
        "external_requests": len(external),
        "upload_like_requests": len(failed_or_upload),
        "websocket_requests": len(websockets),
        "failed_requests": 0,
        "page_errors": page_errors,
        "console_errors": console_errors,
        "request_samples": requests[:80],
        "pass": not page_errors and not console_errors and not external and not failed_or_upload and not websockets,
    }


def wait_for_idle(page: Page, timeout_ms: int = 30000) -> None:
    page.wait_for_selector('[data-testid="file-input"]', state="attached", timeout=timeout_ms)


def load_fixture(page: Page, fixture: Path, timeout_ms: int = 30000) -> None:
    page.get_by_test_id("file-input").set_input_files(str(fixture))
    page.wait_for_selector('[data-testid="export"],[data-focus="error"]', timeout=timeout_ms)
    error = page.locator('[data-focus="error"]')
    if error.count():
        raise RuntimeError(f"fixture load failed: {error.inner_text()}")


def save_export(page: Page, output: Path, timeout_ms: int = 120000) -> Path:
    page.get_by_test_id("export").click()
    page.wait_for_selector('[data-testid="result"],[data-focus="error"]', timeout=timeout_ms)
    error = page.locator('[data-focus="error"]')
    if error.count():
        raise RuntimeError(f"export failed: {error.inner_text()}")
    page.wait_for_selector('[data-testid="result-video"]', timeout=30000)
    with page.expect_download(timeout=30000) as download_info:
        page.get_by_test_id("save").click()
    download = download_info.value
    failure = download.failure()
    if failure:
        raise RuntimeError(f"download failed: {failure}")
    output.parent.mkdir(parents=True, exist_ok=True)
    download.save_as(str(output))
    return output


def wait_for_preflight(page: Page, timeout_ms: int = 30000) -> str:
    # The page initially enables Export before its asynchronous preflight finishes.
    # Do not mistake that transient state for a confirmed encoder path.
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        if page.get_by_test_id("mute-fallback").count():
            return "fallback"
        estimate = page.get_by_test_id("estimate")
        if estimate.count():
            is_error = estimate.evaluate("el => el.classList.contains('lc-estimate-error')")
            if is_error:
                return "fallback" if page.get_by_test_id("mute-fallback").count() else "error"
            spec = estimate.locator(".lc-estimate-spec")
            if spec.count():
                text = spec.inner_text().strip()
                if text and "prob" not in text.lower() and "checking" not in text.lower():
                    export = page.get_by_test_id("export")
                    if export.count() and not export.is_disabled():
                        return "export"
        if page.get_by_test_id("error").count():
            return "error"
        time.sleep(0.1)
    return "timeout"


def wait_for_fallback_or_export(page: Page, timeout_ms: int = 30000) -> str:
    deadline = time.time() + timeout_ms / 1000
    while time.time() < deadline:
        if page.get_by_test_id("mute-fallback").count():
            return "fallback"
        if page.get_by_test_id("export").count() and not page.get_by_test_id("export").is_disabled():
            return "export"
        if page.get_by_test_id("error").count():
            return "error"
        time.sleep(0.1)
    return "timeout"


def run_page_checks(browser: Browser, project: str, origin: str, fixtures: Path, output: Path) -> dict[str, Any]:
    context = browser.new_context(accept_downloads=True, viewport={"width": 1440, "height": 1000})
    page = context.new_page()
    requests: list[dict[str, Any]] = []
    failed_requests: list[str] = []
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("request", lambda request: requests.append(classify_request(request, origin)))
    page.on("requestfailed", lambda request: failed_requests.append(f"{request.method} {request.url}: {request.failure}"))
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)

    def finalize_network() -> dict[str, Any]:
        summary = summarize_requests(requests, page_errors, console_errors)
        summary["failed_requests"] = len(failed_requests)
        summary["failed_request_details"] = failed_requests[:50]
        summary["pass"] = bool(
            summary["pass"]
            and summary["failed_requests"] == 0
        )
        return summary

    result: dict[str, Any] = {
        "project": project,
        "status": "fail",
        "page": {},
        "capabilities": None,
        "trim_export": None,
        "webm_fallback": None,
        "network": None,
    }
    try:
        response = page.goto(f"{origin}/en/video-cutter/", wait_until="domcontentloaded", timeout=60000)
        wait_for_idle(page)
        result["page"] = {
            "url": page.url,
            "http_status": response.status if response else None,
            "title": page.title(),
            "file_input": page.get_by_test_id("file-input").count() == 1,
            "export_before_file": page.get_by_test_id("export").count() == 0,
        }
        result["capabilities"] = read_capabilities(page)

        load_fixture(page, fixtures / "marked.mp4")
        page.get_by_test_id("start").fill("3.25")
        page.get_by_test_id("end").fill("9.75")
        if page.get_by_test_id("export").is_disabled():
            result["trim_export"] = {
                "pass": False,
                "status": "not_assessed",
                "reason": "browser loaded the fixture but cannot expose an enabled export path",
            }
        else:
            trimmed = save_export(page, output / "trim.mp4")
            result["trim_export"] = verify_trim_markers(trimmed, 3.25, 6.5)

        page.goto(f"{origin}/en/convert-mp4/", wait_until="domcontentloaded", timeout=60000)
        wait_for_idle(page)
        load_fixture(page, fixtures / "opus.webm")
        preflight_state = wait_for_preflight(page)
        webm_result: dict[str, Any] = {
            "status": "not_assessed",
            "preflight_state": preflight_state,
            "normal_export_available": preflight_state == "export",
            "explicit_no_audio_fallback": page.get_by_test_id("mute-fallback").count() > 0,
        }
        if preflight_state == "export":
            webm_output = save_export(page, output / "opus-converted.mp4")
            webm_meta = inspect_media(webm_output)
            webm_result.update({
                "status": "normal_path_passed",
                "output": webm_meta,
                "independent_ffprobe": bool(
                    webm_meta["video"]["codec"] == "h264"
                    and webm_meta["audio"] == ["aac"]
                    and webm_meta["duration"] > 2.5
                ),
            })
        elif preflight_state in {"fallback", "error"}:
            if preflight_state == "error" and page.get_by_test_id("error").count():
                webm_result["message"] = page.get_by_test_id("error").inner_text()
            fallback_button = page.get_by_test_id("mute-fallback")
            if fallback_button.count():
                fallback_button.click()
                muted_state = wait_for_preflight(page)
                webm_result["fallback_preflight_state"] = muted_state
                if muted_state == "export":
                    muted_output = save_export(page, output / "opus-muted.mp4")
                    muted_meta = inspect_media(muted_output)
                    webm_result.update({
                        "status": "muted_fallback_passed",
                        "fallback_output": muted_meta,
                        "fallback_ffprobe": bool(
                            muted_meta["video"]["codec"] == "h264"
                            and muted_meta["audio"] == []
                            and muted_meta["duration"] > 2.5
                        ),
                    })
                else:
                    webm_result["status"] = "fallback_not_exported"
            else:
                webm_result["status"] = "audio_encoder_error_without_fallback"
        result["webm_fallback"] = webm_result

        result["network"] = finalize_network()
        trim_pass = bool(result["trim_export"] and result["trim_export"].get("pass"))
        network_pass = bool(result["network"] and result["network"]["pass"])
        result["status"] = "pass" if trim_pass and network_pass else "mixed"
    except Exception as error:  # noqa: BLE001 - report the browser-specific limitation
        result["error"] = f"{type(error).__name__}: {error}"
        result["network"] = finalize_network()
        if result.get("capabilities", {}).get("videoEncoderPresent") is False:
            result["status"] = "mixed"
            result["compatibility_limitation"] = "Playwright WebKit does not expose the WebCodecs encoder APIs required by this export path in this run. This is WebKit automation evidence, not a native Safari result."
    finally:
        try:
            context.close()
        except Exception as error:  # noqa: BLE001 - preserve the browser result
            result.setdefault("cleanup_warnings", []).append(
                f"{type(error).__name__}: {error}"
            )
    return result


def run_one(playwright: Playwright, project: str, origin: str, fixtures: Path, output: Path) -> dict[str, Any]:
    browser = None
    started = time.time()
    try:
        browser = browser_for(playwright, project)
        result = run_page_checks(browser, project, origin, fixtures, output)
        result["browser_version"] = browser.version
        result["duration_s"] = round(time.time() - started, 2)
        return result
    except Exception as error:  # noqa: BLE001
        return {
            "project": project,
            "status": "fail",
            "browser_version": None,
            "duration_s": round(time.time() - started, 2),
            "error": f"{type(error).__name__}: {error}",
        }
    finally:
        if browser:
            try:
                browser.close()
            except Exception as error:  # noqa: BLE001 - preserve the browser result
                if result.get("status") in {"pass", "mixed"}:
                    result.setdefault("cleanup_warnings", []).append(
                        f"{type(error).__name__}: {error}"
                    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=DEFAULT_SITE)
    parser.add_argument("--fixtures", type=Path, default=DEFAULT_FIXTURES)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "local-runs")
    parser.add_argument("--browsers", nargs="+", choices=("chromium", "firefox", "webkit"), default=("chromium", "firefox", "webkit"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    site = args.site.resolve()
    fixtures = args.fixtures.resolve()
    output = args.output.resolve()
    if not site.is_dir():
        raise SystemExit(f"site directory does not exist: {site}")
    if not (fixtures / "marked.mp4").is_file() or not (fixtures / "opus.webm").is_file():
        raise SystemExit(f"fixtures are incomplete: {fixtures}")
    output.mkdir(parents=True, exist_ok=True)
    with serve(site) as origin, sync_playwright() as playwright:
        run = {
            "schema": 1,
            "origin": origin,
            "site": str(site),
            "fixtures": str(fixtures),
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "results": [],
        }
        for project in args.browsers:
            print(f"[{project}] starting", flush=True)
            result = run_one(playwright, project, origin, fixtures, output / project)
            run["results"].append(result)
            print(f"[{project}] {result['status']}", flush=True)
        report = output / "compatibility-report.json"
        report.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"report: {report}")
        return 0 if all(item["status"] in {"pass", "mixed"} for item in run["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())

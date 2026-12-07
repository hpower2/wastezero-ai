#!/usr/bin/env python3
"""WasteZero AI — Zero-Dependency Dark-Mode Web Dashboard & JSON API Server.

Usage:
    python3 -u app.py [--host 127.0.0.1] [--port 8080]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from wastezero_engine.logging_util import log
from wastezero_engine.models import FileInput
from wastezero_engine.samples import get_sample, list_samples
from wastezero_engine.scanner import render_markdown_report, scan_files, scan_github_repo

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
INDEX_HTML_PATH = os.path.join(WEB_DIR, "index.html")
MAX_BODY_BYTES = 2 * 1024 * 1024


class WasteZeroHandler(BaseHTTPRequestHandler):
    """HTTP request handler for WasteZero AI dashboard and REST API."""

    server_version = "WasteZeroAI/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        log(f"HTTP {self.address_string()} - {format % args}")

    def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html_bytes: bytes, status: int = HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_bytes)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(html_bytes)

    def _read_json_body(self) -> dict[str, Any]:
        length_hdr = self.headers.get("Content-Length", "0")
        try:
            length = int(length_hdr)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header") from exc
        if length < 0 or length > MAX_BODY_BYTES:
            raise ValueError(f"Request body exceeds maximum size ({MAX_BODY_BYTES} bytes)")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON payload: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON payload must be an object")
        return data

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            if not os.path.isfile(INDEX_HTML_PATH):
                self._send_json({"error": "Dashboard HTML not found"}, status=HTTPStatus.NOT_FOUND)
                return
            with open(INDEX_HTML_PATH, "rb") as fh:
                self._send_html(fh.read())
            return

        if path == "/api/health":
            self._send_json({"status": "ok", "service": "wastezero-ai", "version": "1.0.0"})
            return

        if path == "/api/samples":
            self._send_json({"samples": list_samples()})
            return

        self._send_json({"error": f"Unknown endpoint: {path}"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/scan/sample":
            sample_id = str(body.get("sample_id", "")).strip()
            if not sample_id:
                self._send_json({"error": "Missing required field: sample_id"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                sample = get_sample(sample_id)
            except KeyError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            report = scan_files(sample["files"], target=sample["name"], source_type="sample")
            data = report.to_dict()
            data["markdown_report"] = render_markdown_report(report)
            self._send_json(data)
            return

        if path == "/api/scan/github":
            repo = str(body.get("repo", "")).strip()
            if not repo:
                self._send_json({"error": "Missing required field: repo"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                report = scan_github_repo(repo)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # noqa: BLE001
                log(f"GitHub scan failed for {repo}: {exc}", level="WARN")
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_GATEWAY)
                return
            data = report.to_dict()
            data["markdown_report"] = render_markdown_report(report)
            self._send_json(data)
            return

        if path == "/api/scan/custom":
            raw_files = body.get("files")
            target = str(body.get("target") or "custom-manifest").strip()
            if not isinstance(raw_files, list) or not raw_files:
                self._send_json(
                    {"error": "Field 'files' must be a non-empty list of {path, content} objects"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            file_inputs: list[FileInput] = []
            for item in raw_files:
                if not isinstance(item, dict) or not item.get("path"):
                    self._send_json(
                        {"error": "Each file entry must include a non-empty 'path' string"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                file_inputs.append(FileInput(path=str(item["path"]), content=str(item.get("content", ""))))
            report = scan_files(file_inputs, target=target, source_type="custom")
            data = report.to_dict()
            data["markdown_report"] = render_markdown_report(report)
            self._send_json(data)
            return

        self._send_json({"error": f"Unknown endpoint: {path}"}, status=HTTPStatus.NOT_FOUND)


def create_server(host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    """Instantiate the ThreadingHTTPServer (useful for tests and CLI)."""
    return ThreadingHTTPServer((host, port), WasteZeroHandler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WasteZero AI Web Dashboard Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    args = parser.parse_args(argv)

    server = create_server(args.host, args.port)
    actual_port = server.server_address[1]
    log(f"WasteZero AI dashboard listening on http://{args.host}:{actual_port}")
    log("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log("Shutting down WasteZero AI server...")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

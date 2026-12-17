#!/usr/bin/env python3
"""Development static file server with HTTP Range support for the ROVA dev map stack.

MapLibre Native reads `pmtiles://http://...` archives with HTTP range requests, and the ROVA
offline package downloader resumes with `Range: bytes=<n>-`. Python's built-in http.server does
not implement Range, so this small server does. Development only: binds to 127.0.0.1 by default
(the Android emulator reaches the host loopback at 10.0.2.2).

Routes:
  /style/<file>                               -> data/style/<file>
  /api/v1/maps/regions                        -> data/api/regions.json            (contract RegionPage)
  /api/v1/maps/regions/<id>                   -> data/api/regions/<id>/detail.json (MapRegionDetail)
  /api/v1/maps/regions/<id>/manifest          -> data/api/regions/<id>/manifest.template.json with
                                                 {{BASE}}, {{EXPIRES_AT}}, {{EXPIRES_UNIX}} filled in
                                                 per request (PackageManifest, fresh signed-URL expiry)
  /api/v1/maps/files/<token>                  -> data/<files.json[token]>          (Range supported)
  /<path>                                     -> data/<path>   (tiles/, fonts/, sprites/, LICENSES/)

Test hooks (debug only):
  ?expires=<unix seconds>  responds 403 when the time has passed (simulates an expired signed URL)
  --url-ttl-seconds N      lifetime of manifest download URLs (default 3600, like the backend)
  --throttle-kbps N        limits each response body to about N KiB/s (exercise pause/resume)
"""
import argparse
import email.utils
import json
import mimetypes
import os
import re
import sys
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CONTENT_TYPES = {
    ".json": "application/json",
    ".geojson": "application/geo+json",
    ".pbf": "application/x-protobuf",
    ".pmtiles": "application/octet-stream",
    ".png": "image/png",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}
RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
API_PREFIX = "/api/v1/maps/"


class RangeHandler(BaseHTTPRequestHandler):
    server_version = "ROVA-devmaps/0.1"
    protocol_version = "HTTP/1.1"
    data_root = "."
    style_root = "."
    throttle_bps = 0
    url_ttl_seconds = 3600

    def log_message(self, fmt, *args):  # no client addresses in logs
        sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def _api_file(self, rel):
        full = os.path.realpath(os.path.join(self.data_root, "api", rel))
        api_root = os.path.realpath(os.path.join(self.data_root, "api"))
        if not full.startswith(api_root + os.sep) or not os.path.isfile(full):
            return None
        return full

    def _serve_json(self, body, head):
        data = body.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head:
            self.wfile.write(data)

    def _api(self, path, head):
        """Contract-shaped map API (debug only). Returns True when the request was handled."""
        parts = [p for p in path[len(API_PREFIX):].split("/") if p]
        if parts == ["regions"]:
            full = self._api_file("regions.json")
        elif len(parts) == 2 and parts[0] == "regions" and SAFE_ID_RE.match(parts[1]):
            full = self._api_file(os.path.join("regions", parts[1], "detail.json"))
        elif len(parts) == 3 and parts[0] == "regions" and parts[2] == "manifest" and SAFE_ID_RE.match(parts[1]):
            full = self._api_file(os.path.join("regions", parts[1], "manifest.template.json"))
            if full is None:
                self._send_error(HTTPStatus.NOT_FOUND, "package_not_available")
                return True
            expires = int(time.time()) + self.url_ttl_seconds
            base = "http://%s" % (self.headers.get("Host") or "127.0.0.1")
            with open(full, "r", encoding="utf-8") as f:
                body = f.read()
            body = (body.replace("{{BASE}}", base)
                        .replace("{{EXPIRES_UNIX}}", str(expires))
                        .replace("{{EXPIRES_AT}}", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(expires))))
            self._serve_json(body, head)
            return True
        elif len(parts) == 2 and parts[0] == "files" and SAFE_ID_RE.match(parts[1]):
            index = self._api_file("files.json")
            rel = None
            if index is not None:
                with open(index, "r", encoding="utf-8") as f:
                    rel = json.load(f).get(parts[1])
            self._serve_file(self._resolve("/" + rel) if rel else None, head)
            return True
        else:
            return False
        if full is None:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")
            return True
        with open(full, "r", encoding="utf-8") as f:
            self._serve_json(f.read(), head)
        return True

    def _resolve(self, url_path):
        path = urllib.parse.unquote(url_path)
        if path.startswith("/style/"):
            root, rel = self.style_root, path[len("/style/"):]
        else:
            root, rel = self.data_root, path.lstrip("/")
        full = os.path.realpath(os.path.join(root, rel))
        if not full.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(full):
            return None
        return full

    def _send_error(self, status, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self._serve(head=True)

    def do_GET(self):
        self._serve(head=False)

    def _serve(self, head):
        parsed = urllib.parse.urlsplit(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        expires = query.get("expires")
        if expires and expires[0].isdigit() and int(expires[0]) < time.time():
            self._send_error(HTTPStatus.FORBIDDEN, "download URL expired")
            return
        if parsed.path.startswith(API_PREFIX):
            if self._api(parsed.path, head):
                return
        self._serve_file(self._resolve(parsed.path), head)

    def _serve_file(self, full, head):
        if full is None:
            self._send_error(HTTPStatus.NOT_FOUND, "not found")
            return True
        stat = os.stat(full)
        size = stat.st_size
        etag = '"%x-%x"' % (size, int(stat.st_mtime))
        start, end, status = 0, size - 1, HTTPStatus.OK
        range_header = self.headers.get("Range")
        if_range = self.headers.get("If-Range")
        if range_header and (if_range is None or if_range == etag):
            match = RANGE_RE.match(range_header.strip())
            if not match or (match.group(1) == "" and match.group(2) == ""):
                self._send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "bad range")
                return
            if match.group(1) == "":  # suffix range: last N bytes
                length = int(match.group(2))
                start, end = max(0, size - length), size - 1
            else:
                start = int(match.group(1))
                end = int(match.group(2)) if match.group(2) else size - 1
                end = min(end, size - 1)
            if start >= size or start > end:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = HTTPStatus.PARTIAL_CONTENT
        length = end - start + 1
        ext = os.path.splitext(full)[1].lower()
        self.send_response(status)
        self.send_header("Content-Type", CONTENT_TYPES.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("ETag", etag)
        self.send_header("Last-Modified", email.utils.formatdate(stat.st_mtime, usegmt=True))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        if head:
            return
        with open(full, "rb") as f:
            f.seek(start)
            remaining = length
            chunk = 64 * 1024 if not self.throttle_bps else max(1024, self.throttle_bps // 10)
            while remaining > 0:
                data = f.read(min(chunk, remaining))
                if not data:
                    break
                try:
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(data)
                if self.throttle_bps:
                    time.sleep(len(data) / float(self.throttle_bps))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--data", default=os.path.join(here, "data"))
    parser.add_argument("--throttle-kbps", type=int, default=0)
    parser.add_argument("--url-ttl-seconds", type=int, default=3600)
    args = parser.parse_args()
    RangeHandler.data_root = os.path.realpath(args.data)
    RangeHandler.style_root = os.path.realpath(os.path.join(args.data, "style"))
    RangeHandler.throttle_bps = args.throttle_kbps * 1024
    RangeHandler.url_ttl_seconds = max(1, args.url_ttl_seconds)
    httpd = ThreadingHTTPServer((args.bind, args.port), RangeHandler)
    httpd.daemon_threads = True
    print("ROVA dev map server on http://%s:%d (emulator: http://10.0.2.2:%d), data=%s, throttle=%s KiB/s"
          % (args.bind, args.port, args.port, RangeHandler.data_root, args.throttle_kbps or "off"), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

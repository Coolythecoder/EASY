from __future__ import annotations

import http.server
from pathlib import Path

from .file_types import content_headers_for_path


class EasyStaticRequestHandler(http.server.SimpleHTTPRequestHandler):
    """Static handler with explicit E@SY MIME/media headers."""

    def end_headers(self) -> None:
        for name, value in content_headers_for_path(self.path).items():
            if name.lower() == "content-type":
                continue
            self.send_header(name, value)
        super().end_headers()

    def guess_type(self, path: str) -> str:
        headers = content_headers_for_path(Path(path))
        content_type = headers.get("Content-Type")
        if content_type is not None:
            return content_type
        return super().guess_type(path)

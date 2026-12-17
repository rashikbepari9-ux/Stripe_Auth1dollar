from http.server import BaseHTTPRequestHandler
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from core import run_check
except Exception as _import_err:
    run_check = None
    _IMPORT_ERROR = str(_import_err)
else:
    _IMPORT_ERROR = None


def _extract_card(path: str, query: dict) -> str:
    """Extract card from ?card=... OR path segments /check/NUM/MM/YY/CVV"""
    # 1. query: ?card=4111|12|28|123  OR  ?card=4111/12/28/123
    if "card" in query and query["card"]:
        return query["card"][0].strip()

    # 2. path segments: /check/4111/12/28/123  OR  /api/check/4111/12/28/123
    parts = [p for p in path.split("/") if p]
    if parts and parts[0] == "api":
        parts = parts[1:]
    if parts and parts[0] == "check":
        parts = parts[1:]

    if len(parts) >= 4:
        return "|".join(parts[:4])

    # 3. single encoded segment: /check/4111%7C12%7C28%7C123
    if len(parts) == 1 and ("|" in parts[0] or "/" in parts[0]):
        return parts[0].strip()

    return ""


class handler(BaseHTTPRequestHandler):
    def _send(self, code: int, data: dict) -> None:
        body = json.dumps(data, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        card = _extract_card(parsed.path, query)

        # No card → health check
        if not card:
            return self._send(200, {
                "ok": True,
                "service": "angels-envy-checker",
                "import_ok": run_check is not None,
                "import_error": _IMPORT_ERROR,
                "usage": [
                    "GET  /check?card=4111111111111111/12/28/123",
                    "GET  /check/4111111111111111/12/28/123",
                    "GET  /api/check?card=4111111111111111/12/28/123",
                    "POST /api/check  {\"card\":\"4111111111111111|12|28|123\"}"
                ],
            })

        if run_check is None:
            return self._send(500, {
                "error": "import failed",
                "detail": _IMPORT_ERROR,
            })

        try:
            result = run_check(card, quiet=True)
            return self._send(200, result)
        except Exception as e:
            return self._send(500, {"error": str(e)})

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, x-api-key")
        self.end_headers()

    def do_POST(self) -> None:
        if run_check is None:
            return self._send(500, {
                "error": "import failed",
                "detail": _IMPORT_ERROR,
            })

        try:
            length = int(self.headers.get("content-length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            body = json.loads(raw or b"{}")
            card = (body.get("card") or os.environ.get("CARD") or "").strip()
            if not card:
                return self._send(400, {"error": "card required"})
            result = run_check(card, quiet=True)
            return self._send(200, result)
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid JSON"})
        except Exception as e:
            return self._send(500, {"error": str(e)})

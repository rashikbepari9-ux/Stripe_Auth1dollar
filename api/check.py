from http.server import BaseHTTPRequestHandler
import json
import os
import sys
from pathlib import Path

# allow importing core.py from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    from core import run_check
except Exception as _import_err:
    run_check = None
    _IMPORT_ERROR = str(_import_err)
else:
    _IMPORT_ERROR = None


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
        self._send(200, {
            "ok": True,
            "service": "angels-envy-checker",
            "runtime": "vercel",
            "import_ok": run_check is not None,
            "import_error": _IMPORT_ERROR,
            "usage": "POST /api/check with JSON: {\"card\":\"4111...|12|28|123\"}",
        })

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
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
                return self._send(400, {"error": "card required (number|mm|yy|cvv)"})
            result = run_check(card, quiet=True)
            return self._send(200, result)
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid JSON"})
        except Exception as e:
            return self._send(500, {"error": str(e)})

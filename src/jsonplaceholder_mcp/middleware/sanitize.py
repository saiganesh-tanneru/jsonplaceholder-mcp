import re

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class SanitizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Body sanitization happens at the tool level via Pydantic validators.
        # This middleware enforces origin validation (DNS rebinding protection).
        origin = request.headers.get("origin", "")
        host = request.headers.get("host", "").split(":")[0]
        if origin and origin not in ("", f"http://{host}", f"https://{host}"):
            from starlette.responses import JSONResponse

            return JSONResponse({"error": "origin not allowed"}, status_code=403)
        return await call_next(request)

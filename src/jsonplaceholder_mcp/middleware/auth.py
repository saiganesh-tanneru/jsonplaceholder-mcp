import aiohttp
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

SKIP_PATHS = {"/health", "/metrics"}


class OAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, introspection_url: str, client_id: str, client_secret: str):
        super().__init__(app)
        self.introspection_url = introspection_url
        self.client_id = client_id
        self.client_secret = client_secret

    async def dispatch(self, request: Request, call_next):
        if request.url.path in SKIP_PATHS or not self.introspection_url:
            return await call_next(request)

        token = request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not token:
            return JSONResponse({"error": "missing token"}, status_code=401)

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.introspection_url,
                data={"token": token},
                auth=aiohttp.BasicAuth(self.client_id, self.client_secret),
            ) as r:
                if r.status != 200:
                    return JSONResponse({"error": "introspection failed"}, status_code=401)
                body = await r.json()

        if not body.get("active"):
            return JSONResponse({"error": "inactive token"}, status_code=401)

        return await call_next(request)

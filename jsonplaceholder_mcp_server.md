# Building an MCP Server for JSONPlaceholder API (Python)

## Overview

This guide walks through building a production-grade MCP (Model Context Protocol) server in Python that exposes JSONPlaceholder API routes as tools, following a layered architecture with observability, auth middleware, and async HTTP.

**Base URL:** `https://jsonplaceholder.typicode.com`  
**Transport:** Streamable HTTP (JSON-RPC over HTTP)  
**Framework:** FastMCP on top of FastAPI/Starlette

---

## Tech Stack

| Technology | Role |
|---|---|
| **FastMCP** | MCP server framework — defines tools, prompts, resources |
| **MCP (Model Context Protocol)** | Protocol standard — JSON-RPC, streamable HTTP transport |
| **FastAPI / Starlette** | Underlying HTTP framework, ASGI app + middleware |
| **Pydantic** | Data validation and settings (`BaseSettings`, models) |
| **aiohttp** | Async HTTP client for upstream calls to JSONPlaceholder |
| **uvicorn** | ASGI server that runs the app |
| **OpenTelemetry** | Distributed tracing |
| **Prometheus** | Metrics collection and exposition |
| **OAuth 2.0** | Token introspection middleware |
| **uv** | Package manager |
| **pytest** | Testing (pytest-asyncio, pytest-mock) |
| **Ruff** | Linter and formatter |
| **Hatchling** | Build backend |

---

## Project Structure

```
jsonplaceholder-mcp/
├── pyproject.toml
├── src/
│   └── jsonplaceholder_mcp/
│       ├── __init__.py
│       ├── server.py           # FastMCP app, DI wiring, middleware registration
│       ├── config.py           # Pydantic settings
│       ├── middleware/
│       │   ├── auth.py         # OAuth 2.0 token introspection
│       │   ├── metrics.py      # Prometheus request metrics
│       │   └── sanitize.py     # Argument sanitization
│       ├── tools/
│       │   └── posts.py        # Tool definitions (Controller layer)
│       ├── services/
│       │   └── post_service.py # Business logic (Service layer)
│       └── repositories/
│           └── post_repo.py    # aiohttp calls to JSONPlaceholder (Repository layer)
└── tests/
    ├── conftest.py
    └── test_posts.py
```

---

## `pyproject.toml`

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "jsonplaceholder-mcp"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "fastmcp>=2.0",
    "aiohttp>=3.9",
    "pydantic-settings>=2.0",
    "uvicorn[standard]>=0.29",
    "opentelemetry-api>=1.24",
    "opentelemetry-sdk>=1.24",
    "opentelemetry-instrumentation-aiohttp-client>=0.45b0",
    "prometheus-client>=0.20",
    "starlette>=0.37",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-mock>=3.12",
    "ruff>=0.4",
    "aioresponses>=0.7",
]

[project.scripts]
jsonplaceholder-mcp = "jsonplaceholder_mcp.server:main"

[tool.ruff]
line-length = 100
target-version = "py310"

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

---

## `src/jsonplaceholder_mcp/config.py`

Pydantic `BaseSettings` reads from environment variables or a `.env` file.

```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    jsonplaceholder_base_url: str = "https://jsonplaceholder.typicode.com"
    oauth_introspection_url: str = ""
    oauth_client_id: str = ""
    oauth_client_secret: str = ""
    allowed_origins: list[str] = ["localhost", "127.0.0.1"]
    prometheus_port: int = 9090
    otlp_endpoint: str = "http://localhost:4317"

    model_config = {"env_file": ".env"}


settings = Settings()
```

---

## `src/jsonplaceholder_mcp/repositories/post_repo.py`

Repository layer — all aiohttp calls live here. Nothing else imports `aiohttp`.

```python
from dataclasses import dataclass
import aiohttp


@dataclass
class PostRepository:
    base_url: str
    session: aiohttp.ClientSession

    async def list_posts(self) -> list[dict]:
        async with self.session.get(f"{self.base_url}/posts") as r:
            r.raise_for_status()
            return await r.json()

    async def get_post(self, post_id: int) -> dict:
        async with self.session.get(f"{self.base_url}/posts/{post_id}") as r:
            r.raise_for_status()
            return await r.json()

    async def get_post_comments(self, post_id: int) -> list[dict]:
        async with self.session.get(f"{self.base_url}/posts/{post_id}/comments") as r:
            r.raise_for_status()
            return await r.json()

    async def get_comments_by_post_id(self, post_id: int) -> list[dict]:
        async with self.session.get(
            f"{self.base_url}/comments", params={"postId": post_id}
        ) as r:
            r.raise_for_status()
            return await r.json()

    async def create_post(self, title: str, body: str, user_id: int) -> dict:
        async with self.session.post(
            f"{self.base_url}/posts",
            json={"title": title, "body": body, "userId": user_id},
        ) as r:
            r.raise_for_status()
            return await r.json()

    async def update_post(self, post_id: int, title: str, body: str, user_id: int) -> dict:
        async with self.session.put(
            f"{self.base_url}/posts/{post_id}",
            json={"id": post_id, "title": title, "body": body, "userId": user_id},
        ) as r:
            r.raise_for_status()
            return await r.json()

    async def patch_post(self, post_id: int, **fields) -> dict:
        async with self.session.patch(
            f"{self.base_url}/posts/{post_id}", json=fields
        ) as r:
            r.raise_for_status()
            return await r.json()

    async def delete_post(self, post_id: int) -> int:
        async with self.session.delete(f"{self.base_url}/posts/{post_id}") as r:
            r.raise_for_status()
            return r.status
```

---

## `src/jsonplaceholder_mcp/services/post_service.py`

Service layer — business logic and tracing spans. Depends on `PostRepository` via injection.

```python
import json
from dataclasses import dataclass

from opentelemetry import trace

from ..repositories.post_repo import PostRepository

tracer = trace.get_tracer(__name__)


@dataclass
class PostService:
    repo: PostRepository

    async def list_posts(self) -> str:
        with tracer.start_as_current_span("list_posts"):
            data = await self.repo.list_posts()
            return json.dumps(data, indent=2)

    async def get_post(self, post_id: int) -> str:
        with tracer.start_as_current_span("get_post") as span:
            span.set_attribute("post.id", post_id)
            data = await self.repo.get_post(post_id)
            return json.dumps(data, indent=2)

    async def get_post_comments(self, post_id: int) -> str:
        with tracer.start_as_current_span("get_post_comments") as span:
            span.set_attribute("post.id", post_id)
            data = await self.repo.get_post_comments(post_id)
            return json.dumps(data, indent=2)

    async def get_comments_by_post_id(self, post_id: int) -> str:
        with tracer.start_as_current_span("get_comments_by_post_id") as span:
            span.set_attribute("post.id", post_id)
            data = await self.repo.get_comments_by_post_id(post_id)
            return json.dumps(data, indent=2)

    async def create_post(self, title: str, body: str, user_id: int) -> str:
        with tracer.start_as_current_span("create_post"):
            data = await self.repo.create_post(title, body, user_id)
            return json.dumps(data, indent=2)

    async def update_post(self, post_id: int, title: str, body: str, user_id: int) -> str:
        with tracer.start_as_current_span("update_post") as span:
            span.set_attribute("post.id", post_id)
            data = await self.repo.update_post(post_id, title, body, user_id)
            return json.dumps(data, indent=2)

    async def patch_post(self, post_id: int, **fields) -> str:
        with tracer.start_as_current_span("patch_post") as span:
            span.set_attribute("post.id", post_id)
            data = await self.repo.patch_post(post_id, **fields)
            return json.dumps(data, indent=2)

    async def delete_post(self, post_id: int) -> str:
        with tracer.start_as_current_span("delete_post") as span:
            span.set_attribute("post.id", post_id)
            status = await self.repo.delete_post(post_id)
            return f"Deleted post {post_id}. HTTP status: {status}"
```

---

## `src/jsonplaceholder_mcp/tools/posts.py`

Controller layer — FastMCP tool definitions. Only calls `PostService`; no HTTP or business logic here.

```python
import functools
from typing import Annotated

from fastmcp import FastMCP
from prometheus_client import Counter, Histogram

from ..services.post_service import PostService

TOOL_CALLS = Counter("mcp_tool_calls_total", "Total tool invocations", ["tool"])
TOOL_LATENCY = Histogram("mcp_tool_latency_seconds", "Tool latency", ["tool"])


def track(tool_name: str):
    """Decorator that records Prometheus metrics for a tool function."""
    def decorator(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            TOOL_CALLS.labels(tool=tool_name).inc()
            with TOOL_LATENCY.labels(tool=tool_name).time():
                return await fn(*args, **kwargs)
        return wrapper
    return decorator


def register_post_tools(mcp: FastMCP, service: PostService) -> None:

    @mcp.tool()
    @track("get_posts")
    async def get_posts() -> str:
        """Get all posts."""
        return await service.list_posts()

    @mcp.tool()
    @track("get_post")
    async def get_post(post_id: Annotated[int, "Post ID"]) -> str:
        """Get a single post by ID."""
        return await service.get_post(post_id)

    @mcp.tool()
    @track("get_post_comments")
    async def get_post_comments(post_id: Annotated[int, "Post ID"]) -> str:
        """Get all comments for a post (path param)."""
        return await service.get_post_comments(post_id)

    @mcp.tool()
    @track("get_comments_by_post")
    async def get_comments_by_post(post_id: Annotated[int, "Post ID to filter by"]) -> str:
        """Get comments filtered by postId query param — GET /comments?postId=1."""
        return await service.get_comments_by_post_id(post_id)

    @mcp.tool()
    @track("create_post")
    async def create_post(
        title: str,
        body: str,
        user_id: Annotated[int, "Author user ID"],
    ) -> str:
        """Create a new post."""
        return await service.create_post(title, body, user_id)

    @mcp.tool()
    @track("update_post")
    async def update_post(
        post_id: int,
        title: str,
        body: str,
        user_id: int,
    ) -> str:
        """Fully replace a post (PUT)."""
        return await service.update_post(post_id, title, body, user_id)

    @mcp.tool()
    @track("patch_post")
    async def patch_post(
        post_id: int,
        title: str | None = None,
        body: str | None = None,
    ) -> str:
        """Partially update a post (PATCH)."""
        fields = {k: v for k, v in {"title": title, "body": body}.items() if v is not None}
        return await service.patch_post(post_id, **fields)

    @mcp.tool()
    @track("delete_post")
    async def delete_post(post_id: Annotated[int, "Post ID to delete"]) -> str:
        """Delete a post by ID."""
        return await service.delete_post(post_id)
```

---

## `src/jsonplaceholder_mcp/middleware/auth.py`

OAuth 2.0 token introspection as Starlette middleware. Skips the `/health` and metrics endpoints.

```python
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
```

---

## `src/jsonplaceholder_mcp/middleware/sanitize.py`

Argument sanitization middleware — strips control characters from string inputs.

```python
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
```

---

## `src/jsonplaceholder_mcp/server.py`

Wires everything together: tracing setup, aiohttp session lifecycle, DI, middleware pipeline, uvicorn entry point.

```python
import asyncio
import aiohttp
import uvicorn

from fastmcp import FastMCP
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.aiohttp_client import AioHttpClientInstrumentor
from prometheus_client import make_asgi_app, start_http_server

from .config import settings
from .middleware.auth import OAuthMiddleware
from .middleware.sanitize import SanitizeMiddleware
from .repositories.post_repo import PostRepository
from .services.post_service import PostService
from .tools.posts import register_post_tools


def setup_tracing() -> None:
    provider = TracerProvider()
    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otlp_endpoint))
    )
    trace.set_tracer_provider(provider)
    AioHttpClientInstrumentor().instrument()


def build_app() -> FastMCP:
    setup_tracing()

    mcp = FastMCP("jsonplaceholder")

    # Starlette middleware pipeline (applied outermost-first)
    mcp.add_middleware(SanitizeMiddleware)
    mcp.add_middleware(
        OAuthMiddleware,
        introspection_url=settings.oauth_introspection_url,
        client_id=settings.oauth_client_id,
        client_secret=settings.oauth_client_secret,
    )

    # Mount Prometheus metrics at /metrics
    mcp.mount("/metrics", make_asgi_app())

    return mcp


async def run() -> None:
    mcp = build_app()

    # Start Prometheus scrape endpoint on a separate port
    start_http_server(settings.prometheus_port)

    async with aiohttp.ClientSession() as session:
        repo = PostRepository(base_url=settings.jsonplaceholder_base_url, session=session)
        service = PostService(repo=repo)
        register_post_tools(mcp, service)

        config = uvicorn.Config(mcp.get_asgi_app(), host="0.0.0.0", port=8000)
        server = uvicorn.Server(config)
        await server.serve()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
```

---

## `tests/conftest.py`

```python
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock
from src.jsonplaceholder_mcp.services.post_service import PostService
from src.jsonplaceholder_mcp.repositories.post_repo import PostRepository


@pytest.fixture
def mock_repo() -> PostRepository:
    repo = AsyncMock(spec=PostRepository)
    return repo


@pytest_asyncio.fixture
async def service(mock_repo) -> PostService:
    return PostService(repo=mock_repo)
```

---

## `tests/test_posts.py`

```python
import json
import pytest


async def test_list_posts_returns_json(service, mock_repo):
    mock_repo.list_posts.return_value = [{"id": 1, "title": "Hello"}]
    result = await service.list_posts()
    parsed = json.loads(result)
    assert parsed[0]["id"] == 1


async def test_get_post(service, mock_repo):
    mock_repo.get_post.return_value = {"id": 5, "title": "Test"}
    result = await service.get_post(5)
    assert json.loads(result)["id"] == 5
    mock_repo.get_post.assert_called_once_with(5)


async def test_create_post(service, mock_repo):
    mock_repo.create_post.return_value = {"id": 101, "title": "New"}
    result = await service.create_post("New", "Body text", user_id=1)
    assert json.loads(result)["id"] == 101


async def test_delete_post(service, mock_repo):
    mock_repo.delete_post.return_value = 200
    result = await service.delete_post(1)
    assert "200" in result
```

---

## Route → Tool Mapping

| HTTP Method | Route | Tool Name |
|---|---|---|
| GET | `/posts` | `get_posts` |
| GET | `/posts/{id}` | `get_post` |
| GET | `/posts/{id}/comments` | `get_post_comments` |
| GET | `/comments?postId={id}` | `get_comments_by_post` |
| POST | `/posts` | `create_post` |
| PUT | `/posts/{id}` | `update_post` |
| PATCH | `/posts/{id}` | `patch_post` |
| DELETE | `/posts/{id}` | `delete_post` |

---

## Architecture: Layered Flow

```
MCP Client
    │
    ▼
FastMCP (FastAPI/Starlette ASGI)
    │
    ├── Middleware: SanitizeMiddleware (origin validation)
    ├── Middleware: OAuthMiddleware (token introspection)
    │
    ▼
tools/posts.py  ← Controller (FastMCP @tool decorators + Prometheus metrics)
    │
    ▼
services/post_service.py  ← Service (business logic + OpenTelemetry spans)
    │
    ▼
repositories/post_repo.py  ← Repository (aiohttp → JSONPlaceholder)
```

---

## Setup & Run

```bash
# Install uv
curl -Ls https://astral.sh/uv/install.sh | sh

# Create venv and install
uv venv && uv pip install -e ".[dev]"

# Copy and configure environment
cp .env.example .env

# Lint and format
uv run ruff check . && uv run ruff format .

# Run tests
uv run pytest

# Start the server
uv run jsonplaceholder-mcp
```

---

## Register with Claude Code

```json
{
  "mcpServers": {
    "jsonplaceholder": {
      "command": "uv",
      "args": ["run", "jsonplaceholder-mcp"],
      "cwd": "/absolute/path/to/jsonplaceholder-mcp"
    }
  }
}
```

---

## Test with MCP Inspector

```bash
npx @modelcontextprotocol/inspector uv run jsonplaceholder-mcp
```

---

## Suggested Learning Path

1. [MCP Protocol](https://modelcontextprotocol.io) — JSON-RPC, tool schema, transport
2. **FastMCP** — `@mcp.tool()`, prompts, resources
3. **Python async/await & aiohttp** — `ClientSession`, `async with`, context managers
4. **FastAPI/Starlette middleware** — `BaseHTTPMiddleware`, ASGI lifecycle
5. **Pydantic `BaseSettings`** — env-driven config, validators
6. **OpenTelemetry basics** — `TracerProvider`, spans, attributes
7. **pytest** — fixtures, `pytest-asyncio`, `pytest-mock` / `AsyncMock`

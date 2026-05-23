import asyncio
import os

import aiohttp
import uvicorn
from fastmcp import FastMCP
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.aiohttp_client import AioHttpClientInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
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
    return FastMCP("jsonplaceholder")


async def run() -> None:
    mcp = build_app()

    transport = os.getenv("MCP_TRANSPORT", "stdio").lower()

    async with aiohttp.ClientSession() as session:
        repo = PostRepository(base_url=settings.jsonplaceholder_base_url, session=session)
        service = PostService(repo=repo)
        register_post_tools(mcp, service)

        if transport == "stdio":
            await mcp.run_stdio_async()
        else:
            # Start Prometheus scrape endpoint on a separate port
            start_http_server(settings.prometheus_port)

            # Retrieve the populated Starlette app
            app = mcp.http_app()

            # Add Starlette middleware (applied outermost-first)
            app.add_middleware(SanitizeMiddleware)
            app.add_middleware(
                OAuthMiddleware,
                introspection_url=settings.oauth_introspection_url,
                client_id=settings.oauth_client_id,
                client_secret=settings.oauth_client_secret,
            )

            # Mount Prometheus metrics at /metrics
            app.mount("/metrics", make_asgi_app())

            config = uvicorn.Config(app, host="0.0.0.0", port=8000)
            server = uvicorn.Server(config)
            await server.serve()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()

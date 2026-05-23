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

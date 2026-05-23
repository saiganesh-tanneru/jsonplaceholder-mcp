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

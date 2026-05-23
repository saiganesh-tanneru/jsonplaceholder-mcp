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
        async with self.session.get(f"{self.base_url}/comments", params={"postId": post_id}) as r:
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
        async with self.session.patch(f"{self.base_url}/posts/{post_id}", json=fields) as r:
            r.raise_for_status()
            return await r.json()

    async def delete_post(self, post_id: int) -> int:
        async with self.session.delete(f"{self.base_url}/posts/{post_id}") as r:
            r.raise_for_status()
            return r.status

from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from jsonplaceholder_mcp.repositories.post_repo import PostRepository
from jsonplaceholder_mcp.services.post_service import PostService


@pytest.fixture
def mock_repo() -> PostRepository:
    repo = AsyncMock(spec=PostRepository)
    return repo


@pytest_asyncio.fixture
async def service(mock_repo) -> PostService:
    return PostService(repo=mock_repo)

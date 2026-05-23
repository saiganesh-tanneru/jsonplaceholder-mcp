import json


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

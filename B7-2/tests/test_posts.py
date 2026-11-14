def write(client, headers, title="첫 글", content="AI가 알려준 배포 팁 공유합니다."):
    res = client.post("/api/posts", json={"title": title, "content": content}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def test_create_requires_login(client):
    res = client.post("/api/posts", json={"title": "t", "content": "c"})
    assert res.status_code == 401


def test_crud_by_owner(client, alice):
    post = write(client, alice)
    assert post["author"]["nickname"] == "앨리스" and post["created_at"] == post["updated_at"]

    res = client.put(f"/api/posts/{post['id']}", json={"title": "수정된 글", "content": "내용 수정"}, headers=alice)
    assert res.status_code == 200 and res.json()["title"] == "수정된 글"

    assert client.delete(f"/api/posts/{post['id']}", headers=alice).status_code == 204
    assert client.get(f"/api/posts/{post['id']}").status_code == 404


def test_list_and_detail_are_public(client, alice):
    for i in range(12):
        write(client, alice, f"글 {i}", "x" * 120)
    page1 = client.get("/api/posts", params={"page": 1, "size": 10}).json()
    assert page1["total"] == 12 and len(page1["items"]) == 10
    assert page1["items"][0]["title"] == "글 11"  # 최신순
    assert page1["items"][0]["preview"].endswith("…")
    page2 = client.get("/api/posts", params={"page": 2, "size": 10}).json()
    assert len(page2["items"]) == 2
    detail = client.get(f"/api/posts/{page1['items'][0]['id']}")
    assert detail.status_code == 200 and len(detail.json()["content"]) == 120


def test_only_owner_can_update_or_delete(client, alice, bob):
    post = write(client, alice)
    res = client.put(f"/api/posts/{post['id']}", json={"title": "탈취", "content": "탈취"}, headers=bob)
    assert res.status_code == 403 and res.json()["error"]["code"] == "NOT_POST_OWNER"
    assert client.delete(f"/api/posts/{post['id']}", headers=bob).status_code == 403
    assert client.get(f"/api/posts/{post['id']}").json()["title"] == "첫 글"


def test_validation_and_missing(client, alice):
    res = client.post("/api/posts", json={"title": " ", "content": "내용"}, headers=alice)
    assert res.status_code == 422 and res.json()["error"]["field"] == "title"
    res = client.post("/api/posts", json={"title": "제목"}, headers=alice)
    assert res.status_code == 422
    assert client.put("/api/posts/999", json={"title": "a", "content": "b"}, headers=alice).status_code == 404


def test_frontend_is_served(client):
    res = client.get("/")
    assert res.status_code == 200 and "app.js" in res.text
    assert client.get("/static/app.js").status_code == 200

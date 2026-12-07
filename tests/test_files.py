"""Файлы книг (ДЗ 3): загрузка в хранилище, скачивание тех же байтов, доступ только после входа."""
import hashlib

from app import storage


def test_file_download_requires_authorization(client):
    assert client.get("/api/files/1").status_code == 401


def test_upload_and_download_same_bytes(client, authorized_client):
    data = bytes(range(256)) * 400
    r = authorized_client.post("/api/books/1/files", data={"kind": "scan"},
                               files={"file": ("test.pdf", data, "application/pdf")})
    assert r.status_code == 201
    info = r.json()
    assert info["size"] == len(data)
    assert info["sha256"] == hashlib.sha256(data).hexdigest()
    assert info["object_key"] == f"books/1/{info['id']}-test.pdf"

    # сервис отдаёт перенаправление на подписанную ссылку в хранилище
    r = authorized_client.get(f"/api/files/{info['id']}", follow_redirects=False)
    assert r.status_code == 302
    assert info["object_key"] in r.headers["location"]
    assert "X-Amz-Signature" in r.headers["location"]
    assert hashlib.sha256(storage.read(info["object_key"])).hexdigest() == info["sha256"]


def test_book_card_lists_files(client, authorized_client):
    r = authorized_client.get("/api/books/1")
    assert r.status_code == 200
    assert any(f["filename"] == "test.pdf" for f in r.json()["files"])


def test_unknown_file_is_404(client, authorized_client):
    assert authorized_client.get("/api/files/999999").status_code == 404

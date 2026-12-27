from io import BytesIO
from pathlib import Path

from docx import Document


def test_upload_search_list_and_delete_txt(db_client):
    content = "新华社报道：人工智能技术正在改变新闻编辑部的资料检索方式。资料来源需要保留，事实核查必须依据证据。"
    response = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("news.txt", content.encode("utf-8"), "text/plain")},
    )
    assert response.status_code == 201, response.text
    document = response.json()["data"]
    assert document["status"] == "PROCESSED"
    assert document["chunk_count"] >= 1

    listed = db_client.get("/api/news/knowledge/documents")
    assert listed.status_code == 200
    assert listed.json()["data"][0]["document_id"] == document["document_id"]

    searched = db_client.get("/api/news/knowledge/search", params={"q": "事实核查 证据", "top_k": 3})
    assert searched.status_code == 200
    assert searched.json()["data"]["total"] >= 1
    item = searched.json()["data"]["items"][0]
    assert item["document_id"] == document["document_id"]
    assert "事实核查" in item["snippet"]

    deleted = db_client.delete(f"/api/news/knowledge/documents/{document['document_id']}")
    assert deleted.status_code == 200
    assert db_client.get("/api/news/knowledge/documents").json()["data"] == []
    assert db_client.get("/api/news/knowledge/search", params={"q": "事实核查"}).json()["data"]["total"] == 0


def test_upload_docx(db_client):
    doc = Document()
    doc.add_paragraph("DOCX 资料内容：新闻事实需要可靠来源支持。")
    buffer = BytesIO()
    doc.save(buffer)
    response = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("source.docx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert response.status_code == 201, response.text
    document = response.json()["data"]
    assert document["file_type"] == "docx"
    detail = db_client.get(f"/api/news/knowledge/documents/{document['document_id']}")
    assert detail.status_code == 200
    assert "DOCX 资料内容" in detail.json()["data"]["content"]


def test_get_document_returns_full_content_without_chunk_overlap(db_client):
    # 内容长于单个切片（800 字符），验证返回的是完整原文而不是重叠切片的拼接。
    content = "事实核查需要依据来源，记者必须保留资料出处。\n" * 60
    uploaded = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("long.txt", content.encode("utf-8"), "text/plain")},
    )
    assert uploaded.status_code == 201, uploaded.text
    document = uploaded.json()["data"]
    assert document["chunk_count"] >= 2

    detail = db_client.get(f"/api/news/knowledge/documents/{document['document_id']}")
    assert detail.status_code == 200, detail.text
    data = detail.json()["data"]
    assert data["document_id"] == document["document_id"]
    assert data["filename"] == "long.txt"
    assert data["file_type"] == "txt"
    assert data["status"] == "PROCESSED"
    assert data["content"] == content
    assert data["truncated"] is False


def test_get_document_truncates_long_content(db_client, monkeypatch):
    from app.services import knowledge_service

    monkeypatch.setattr(knowledge_service, "DEFAULT_MAX_CONTENT_CHARS", 10)
    content = "这是一段用于验证截断行为的资料正文。"
    uploaded = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("long.txt", content.encode("utf-8"), "text/plain")},
    )
    document = uploaded.json()["data"]
    data = db_client.get(f"/api/news/knowledge/documents/{document['document_id']}").json()["data"]
    assert data["content"] == content[:10]
    assert data["truncated"] is True


def test_get_document_falls_back_to_chunks_when_original_missing(db_client):
    content = "原件丢失后应退回到已入库的切片内容。"
    uploaded = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("news.txt", content.encode("utf-8"), "text/plain")},
    )
    document = uploaded.json()["data"]
    original = Path("data/knowledge") / f"{document['document_id']}.txt"
    assert original.is_file()
    original.unlink()

    detail = db_client.get(f"/api/news/knowledge/documents/{document['document_id']}")
    assert detail.status_code == 200, detail.text
    assert "原件丢失后应退回到已入库的切片内容" in detail.json()["data"]["content"]


def test_get_failed_document_has_empty_content(db_client):
    failed = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("broken.pdf", b"not a real pdf", "application/pdf")},
    )
    assert failed.status_code == 400
    listed = db_client.get("/api/news/knowledge/documents").json()["data"]
    detail = db_client.get(f"/api/news/knowledge/documents/{listed[0]['document_id']}")
    assert detail.status_code == 200, detail.text
    data = detail.json()["data"]
    assert data["status"] == "FAILED"
    assert data["content"] == ""
    assert data["truncated"] is False
    assert "PDF 解析失败" in data["error_message"]


def test_get_document_not_found_and_requires_auth(db_client):
    missing = db_client.get("/api/news/knowledge/documents/does-not-exist")
    assert missing.status_code == 404
    anonymous = db_client.get(
        "/api/news/knowledge/documents/does-not-exist",
        headers={"Authorization": "Bearer invalid"},
    )
    assert anonymous.status_code == 401


def test_reject_unsupported_file(db_client):
    response = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("bad.exe", b"not allowed", "application/octet-stream")},
    )
    assert response.status_code == 400


def test_reject_empty_search(db_client):
    response = db_client.get("/api/news/knowledge/search", params={"q": "   "})
    assert response.status_code == 400


def test_failed_parse_keeps_traceable_record(db_client):
    response = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("broken.pdf", b"not a real pdf", "application/pdf")},
    )
    assert response.status_code == 400
    assert "PDF 解析失败" in response.json()["message"]

    listed = db_client.get("/api/news/knowledge/documents").json()["data"]
    assert len(listed) == 1
    assert listed[0]["status"] == "FAILED"
    assert listed[0]["chunk_count"] == 0
    assert "PDF 解析失败" in listed[0]["error_message"]

    # 失败资料不得进入检索
    searched = db_client.get("/api/news/knowledge/search", params={"q": "PDF"})
    assert searched.json()["data"]["total"] == 0


def test_oversized_file_is_rejected_without_record(db_client):
    payload = b"a" * (10 * 1024 * 1024 + 1)
    response = db_client.post(
        "/api/news/knowledge/documents",
        files={"file": ("big.txt", payload, "text/plain")},
    )
    assert response.status_code == 400
    assert db_client.get("/api/news/knowledge/documents").json()["data"] == []

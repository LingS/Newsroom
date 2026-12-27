import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.core.llm import LLMError
from app.graph.nodes import create_default_agents
from app.graph.workflow import NewsroomWorkflow
from app.main import create_app
from app.schemas.enums import TaskStatus, WorkflowStage
from tests.fakes import FakeLLM, FakeSearch, make_hit
from tests.test_api_execution import API, HAPPY_RESPONSES, create_task, wait_for_status
from tests.test_auth import login, register


@pytest.fixture
def retry_client(db_settings, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    workflow = NewsroomWorkflow(
        agents=create_default_agents(
            llm=FakeLLM([LLMError("LLM_REQUEST_FAILED", "模型请求失败"), *HAPPY_RESPONSES]),
            search=FakeSearch(default=[make_hit()]),
        )
    )
    with TestClient(create_app(settings=db_settings, workflow=workflow)) as client:
        yield client


def test_retry_returns_accepted_and_persists_system_event_in_order(retry_client, tmp_path):
    client = retry_client
    register(client, "owner")
    client.headers.update(login(client, "owner"))
    task_id = create_task(client)
    path = f"{API}/{task_id}"
    assert client.post(f"{path}/execute").status_code == 202
    wait_for_status(client, task_id, "FAILED")
    previous = client.get(f"{path}/events").json()["data"]

    response = client.post(f"{path}/retry")
    assert response.status_code == 202
    body = response.json()
    assert body["code"] == 0
    task = body["data"]
    assert task["task_id"] == task_id
    assert task["status"] == "RUNNING"
    assert task["current_stage"] == "chief_planning"
    assert task["error"] is None

    wait_for_status(client, task_id, "PENDING_REVIEW")
    client.portal.call(client.app.state.execution_service.wait_for_job, task_id)
    response = client.get(f"{path}/events")
    assert response.status_code == 200
    events = response.json()["data"]
    assert events[:len(previous)] == previous
    marker = events[len(previous)]
    assert marker["agent_name"] == "system"
    assert marker["status"] == "COMPLETED"
    assert marker["output_summary"] == "任务重新执行，从选题规划开始"
    assert events[len(previous) + 1]["output_summary"] == "采编计划已生成"
    assert sum(item["agent_name"] == "system" for item in events) == 1
    with sqlite3.connect(tmp_path / "newsroom-test.db") as db:
        rows = db.execute(
            "SELECT seq, event_id FROM execution_events WHERE task_id=? ORDER BY seq",
            (task_id,),
        ).fetchall()
    assert rows == [(seq, event["log_id"]) for seq, event in enumerate(events, 1)]


@pytest.mark.parametrize(
    ("status", "paused", "locked", "code", "message"),
    [
        (TaskStatus.CREATED, False, False, 2002, "任务当前状态不允许重新执行"),
        (TaskStatus.FAILED, True, False, 2002, "任务已暂停，无法重新执行"),
        (TaskStatus.RUNNING, False, False, 2003, "任务正在执行，请稍后重试"),
        (TaskStatus.FAILED, False, True, 2003, "任务正在执行，请稍后重试"),
    ],
    ids=["not-failed", "paused", "running", "locked"],
)
def test_retry_conflict_does_not_append_events(
    retry_client, status, paused, locked, code, message,
):
    client = retry_client
    register(client, "owner")
    client.headers.update(login(client, "owner"))
    task_id = create_task(client)
    service = client.app.state.task_service
    state = client.portal.call(service.get_task, task_id)
    state.task_status = status
    state.current_stage = {
        TaskStatus.CREATED: WorkflowStage.CREATED,
        TaskStatus.RUNNING: WorkflowStage.CHIEF_PLANNING,
        TaskStatus.FAILED: WorkflowStage.ERROR,
    }[status]
    state.paused = paused
    client.portal.call(service.save_state, state)
    if locked:
        assert client.portal.call(service.try_acquire_lock, task_id, "TEST_LOCK")

    response = client.post(f"{API}/{task_id}/retry")
    assert response.status_code == 409
    assert response.json()["code"] == code
    assert response.json()["message"] == message
    assert client.get(f"{API}/{task_id}/events").json()["data"] == []


def test_retry_authentication_and_admin_access(retry_client, tmp_path):
    client = retry_client
    register(client, "owner")
    register(client, "other")
    owner = login(client, "owner")
    other = login(client, "other")
    client.headers.update(owner)
    task_id = create_task(client)
    path = f"{API}/{task_id}"
    client.headers.pop("Authorization")
    assert client.post(f"{path}/retry").status_code == 401
    assert client.post(f"{path}/retry", headers=other).status_code == 404
    assert client.post(f"{API}/TASK_MISSING/retry", headers=owner).status_code == 404
    with sqlite3.connect(tmp_path / "newsroom-test.db") as db:
        db.execute("UPDATE users SET role='admin' WHERE username='other'")
    admin = login(client, "other")
    assert client.post(f"{API}/TASK_MISSING/retry", headers=admin).status_code == 404
    assert client.post(f"{path}/cancel", headers=admin).status_code == 403
    client.headers.update(owner)
    assert client.post(f"{path}/execute").status_code == 202
    wait_for_status(client, task_id, "FAILED")
    assert client.post(f"{path}/retry", headers=admin).status_code == 202
    wait_for_status(client, task_id, "PENDING_REVIEW")

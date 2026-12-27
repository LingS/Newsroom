"""Tests for Member C task retry orchestration (C-1, C-2, C-3)."""

from __future__ import annotations

import asyncio

import pytest

from app.core.errors import BusyError, ConflictError, NotFoundError
from app.core.llm import LLMError
from app.db.session import dispose_db, init_db
from app.db.task_store import SqlTaskStore
from app.graph.nodes import create_default_agents
from app.graph.workflow import NewsroomWorkflow
from app.schemas.domain import ArticleContent, TaskRequirements
from app.schemas.enums import AgentName, AgentStatus, TaskStatus, WorkflowStage
from app.services.execution_service import ExecutionService
from app.services.report_service import SqlReportStore
from app.services.task_service import TaskService
from app.services.task_store import InMemoryTaskStore
from tests.fakes import FakeLLM, FakeSearch, make_hit
from tests.test_execution_service import (
    APPROVE,
    DRAFT,
    EDIT,
    EXTRACT,
    HAPPY_RESPONSES,
    HUMAN_RESPONSES,
    PLAN,
    QUERIES,
    REQUEST_EDIT,
    SlowLLM,
    VERIFY,
    create_task,
    wait_for_review_ready,
    wait_for_status,
    wait_until_paused,
)

RETRY_PLAN = {
    "topic_analysis": "第二轮重跑重新生成的选题分析文本，用于验证从规划阶段从头执行。",
    "reporting_angles": ["重跑角度一", "重跑角度二"],
    "research_tasks": ["重新搜集最新公开案例"],
    "article_outline": ["导语", "重跑主体", "结语"],
    "verification_points": ["核验重跑来源"],
}

RETRY_DRAFT = {
    "title": "重跑生成的新初稿标题",
    "content": "据公开报道显示，某高校本轮重新执行采编流程后形成新的新闻初稿内容。",
    "research_summary": "第二轮重跑检索已完成。",
    "unverified_claims": [],
}

RETRY_EDIT = {
    "title": "重跑生成的新编辑终稿标题",
    "content": "据公开报道显示，某高校本轮重新执行采编流程后形成新的编辑终稿内容。",
    "structure_changes": "重跑后优化结构",
    "language_changes": "重跑后精简表达",
    "content_changes": "保留事实与来源",
}

RETRY_HAPPY_RESPONSES = [
    RETRY_PLAN,
    QUERIES,
    RETRY_DRAFT,
    RETRY_EDIT,
    EXTRACT,
    VERIFY,
    APPROVE,
]


def _make_service(
    responses,
    *,
    store=None,
    reports=None,
    slow: bool = False,
    max_revision_rounds: int = 2,
):
    resolved_store = store or InMemoryTaskStore()
    tasks = TaskService(resolved_store)
    llm = SlowLLM(responses) if slow else FakeLLM(responses)
    workflow = NewsroomWorkflow(
        agents=create_default_agents(
            llm=llm, search=FakeSearch(default=[make_hit()])
        ),
        max_revision_rounds=max_revision_rounds,
    )
    service = ExecutionService(tasks, workflow=workflow, reports=reports)
    return service, tasks, llm


# ---------------------------------------------------------------------------
# C-1 & C-2: 状态重置、同进程从头重跑、重启恢复重跑与状态校验
# ---------------------------------------------------------------------------


def test_retry_same_process_restarts_from_chief_planning_not_resume():
    """同一进程（同一 MemorySaver）内对失败任务调用 retry，必须从 chief_planning 从头执行。"""
    responses = [
        # Round 1: planning -> reporter (v1) -> editor (v2) -> fact_checker fails
        PLAN,
        QUERIES,
        DRAFT,
        EDIT,
        LLMError("LLM_REQUEST_FAILED", "模型额度耗尽"),
        # Round 2 (retry): full 7-step run starting from chief_planning with new plan
        *RETRY_HAPPY_RESPONSES,
    ]
    service, tasks, llm = _make_service(responses)

    async def scenario():
        created = await create_task(tasks)
        await service.execute(created.task_id)
        await service.wait_for_job(created.task_id)
        failed = await tasks.get_task(created.task_id)
        assert failed.task_status == TaskStatus.FAILED
        assert failed.current_stage == WorkflowStage.ERROR
        assert failed.error is not None
        assert failed.error.code == "LLM_REQUEST_FAILED"
        assert failed.article_version == 2
        assert len(failed.execution_logs) == 4
        old_article_id = failed.article_id
        old_log_ids = [entry.log_id for entry in failed.execution_logs]

        restarted = await service.retry(created.task_id)
        # Immediate return state checks (Table 2 reset rules)
        assert restarted.task_status == TaskStatus.RUNNING
        assert restarted.current_stage == WorkflowStage.CHIEF_PLANNING
        assert restarted.paused is False
        assert restarted.error is None
        assert restarted.editorial_plan is None
        assert restarted.research_sources == []
        assert restarted.research_summary is None
        assert restarted.unverified_claims == []
        assert restarted.draft_article is None
        assert restarted.edited_article is None
        assert restarted.editing_report is None
        assert restarted.editor_source_issues == []
        assert restarted.article_revision is None
        assert restarted.fact_check_report is None
        assert restarted.special_check_report is None
        assert restarted.chief_decision is None
        assert restarted.review_comments is None
        assert restarted.revision_request is None
        assert restarted.human_decision is None
        assert restarted.delivery_package is None
        assert restarted.revision_round == 0
        assert restarted.interface_retry_counts == {}
        # Preserved fields
        assert restarted.topic == created.topic
        assert restarted.description == created.description
        assert restarted.requirements == created.requirements
        assert restarted.article_id == old_article_id
        assert restarted.article_version == 2
        assert [entry.log_id for entry in restarted.execution_logs[:-1]] == old_log_ids
        assert restarted.execution_logs[-1].agent_name == AgentName.SYSTEM

        finished = await wait_for_review_ready(service, tasks, created.task_id)
        events = await service.list_events(created.task_id)
        return failed, finished, events

    failed, finished, events = asyncio.run(scenario())

    # 5 calls in round 1 + 7 calls in round 2 = 12 total LLM calls
    assert len(llm.calls) == 12
    assert finished.editorial_plan is not None
    assert finished.editorial_plan.topic_analysis == RETRY_PLAN["topic_analysis"]
    assert finished.article_id == failed.article_id
    # v1 (draft) -> v2 (edit) in round 1; v3 (retry draft) -> v4 (retry edit) in round 2
    assert finished.article_version == 4
    assert finished.fact_check_report is not None
    assert finished.fact_check_report.article_version == 4
    assert finished.special_check_report is not None
    assert finished.special_check_report.article_version == 4
    assert finished.delivery_package is not None
    assert finished.delivery_package.article_version == 4
    assert finished.error is None

    # Four old logs, the retry marker, and seven logs from the new run.
    assert len(events) == 12
    assert events[3].agent_name == AgentName.FACT_CHECKER
    assert events[3].status == AgentStatus.FAILED
    assert [e.agent_name for e in events[4:]] == [
        AgentName.SYSTEM,
        AgentName.CHIEF_EDITOR,
        AgentName.REPORTER,
        AgentName.EDITOR,
        AgentName.FACT_CHECKER,
        AgentName.SPECIAL_CHECKER,
        AgentName.CHIEF_EDITOR,
        AgentName.DELIVERY_PREPARER,
    ]
    assert events[5].output_summary == "采编计划已生成"


def test_retry_resets_revision_round_and_interface_retry_counts():
    """重跑前清零 revision_round 与 interface_retry_counts，新一轮不受上一轮计数影响。"""
    responses = [
        # Round 1: 1 revision round, then fails at fact_checker
        PLAN,
        QUERIES,
        DRAFT,
        EDIT,
        EXTRACT,
        VERIFY,
        REQUEST_EDIT,
        EDIT,
        LLMError("LLM_REQUEST_FAILED", "网络中断"),
        # Round 2: another full revision round is still allowed because revision_round was reset to 0
        RETRY_PLAN,
        QUERIES,
        RETRY_DRAFT,
        RETRY_EDIT,
        EXTRACT,
        VERIFY,
        REQUEST_EDIT,
        RETRY_EDIT,
        EXTRACT,
        VERIFY,
        APPROVE,
    ]
    service, tasks, _ = _make_service(responses, max_revision_rounds=1)

    async def scenario():
        created = await create_task(tasks)
        await service.execute(created.task_id)
        await service.wait_for_job(created.task_id)
        failed = await tasks.get_task(created.task_id)
        assert failed.task_status == TaskStatus.FAILED
        assert failed.revision_round == 1

        # Seed interface retry count to confirm retry() clears it too
        failed.interface_retry_counts = {"llm": 2, "search": 1}
        await tasks.save_state(failed)

        restarted = await service.retry(created.task_id)
        assert restarted.revision_round == 0
        assert restarted.interface_retry_counts == {}

        return await wait_for_review_ready(service, tasks, created.task_id)

    finished = asyncio.run(scenario())
    assert finished.revision_round == 1
    assert finished.task_status == TaskStatus.PENDING_REVIEW
    assert finished.delivery_package is not None


def test_retry_after_restart_recovered_failed_task_succeeds_without_checkpoint(tmp_path):
    """验收标准(5)：服务重启恢复产生的 FAILED (WORKER_RESTARTED) 任务可正常重新执行。"""
    url = f"sqlite+aiosqlite:///{tmp_path / 'restart-retry.db'}"

    async def scenario():
        factory = await init_db(url)
        try:
            store = SqlTaskStore(factory)
            tasks = TaskService(store)
            created = await create_task(tasks)
            state = await tasks.get_task(created.task_id)
            state.task_status = TaskStatus.RUNNING
            state.current_stage = WorkflowStage.RESEARCH
            state.paused = True
            await tasks.save_state(state)

            # Simulate fresh process with empty MemorySaver
            restarted_workflow = NewsroomWorkflow(
                agents=create_default_agents(
                    llm=FakeLLM(RETRY_HAPPY_RESPONSES),
                    search=FakeSearch(default=[make_hit()]),
                )
            )
            restarted_service = ExecutionService(
                tasks,
                workflow=restarted_workflow,
                reports=SqlReportStore(factory),
            )
            recovered = await restarted_service.recover_stale_tasks()
            assert recovered == 1
            failed = await tasks.get_task(created.task_id)
            assert failed.task_status == TaskStatus.FAILED
            assert failed.error is not None
            assert failed.error.code == "WORKER_RESTARTED"

            started = await restarted_service.retry(created.task_id)
            assert started.task_status == TaskStatus.RUNNING
            assert started.current_stage == WorkflowStage.CHIEF_PLANNING

            finished = await wait_for_review_ready(
                restarted_service, tasks, created.task_id
            )
            events = await restarted_service.list_events(created.task_id)
            return finished, events
        finally:
            await dispose_db()

    finished, events = asyncio.run(scenario())
    assert finished.article_version == 2
    assert finished.delivery_package is not None
    assert events[0].agent_name == AgentName.SYSTEM
    assert events[1].agent_name == AgentName.CHIEF_EDITOR
    assert events[1].output_summary == "采编计划已生成"
    assert len(events) == 8


def test_retry_rejects_non_failed_paused_running_and_missing_tasks():
    """验证表 1 / 表 4 全部不允许重新执行的状态与异常类型。"""

    async def scenario():
        # 1. Missing task -> NotFoundError (404 / 2001)
        service, tasks, _ = _make_service(HAPPY_RESPONSES)
        with pytest.raises(NotFoundError):
            await service.retry("TASK_NOT_FOUND")

        # 2. CREATED -> ConflictError (409 / 2002)
        created = await create_task(tasks)
        with pytest.raises(ConflictError, match="不允许重新执行"):
            await service.retry(created.task_id)

        # 3. CREATED + paused -> ConflictError (409 / 2002)
        await service.pause(created.task_id)
        with pytest.raises(ConflictError, match="已暂停"):
            await service.retry(created.task_id)
        await service.resume(created.task_id)

        # 4. PENDING_REVIEW -> ConflictError
        await wait_for_review_ready(service, tasks, created.task_id)
        with pytest.raises(ConflictError, match="不允许重新执行"):
            await service.retry(created.task_id)

        # 5. DELIVERED -> ConflictError
        await service.confirm_delivery(created.task_id, confirmed=True)
        with pytest.raises(ConflictError, match="不允许重新执行"):
            await service.retry(created.task_id)

        # 6. TERMINATED -> ConflictError
        cancelled = await create_task(tasks)
        await tasks.cancel_task(cancelled.task_id)
        with pytest.raises(ConflictError, match="不允许重新执行"):
            await service.retry(cancelled.task_id)

        # 7. HUMAN_REVIEW -> ConflictError
        h_service, h_tasks, _ = _make_service(HUMAN_RESPONSES)
        h_task = await create_task(h_tasks)
        await h_service.execute(h_task.task_id)
        await wait_for_status(h_tasks, h_task.task_id, TaskStatus.HUMAN_REVIEW)
        await h_service.wait_for_job(h_task.task_id)
        with pytest.raises(ConflictError, match="不允许重新执行"):
            await h_service.retry(h_task.task_id)

        # 8. RUNNING (active background job) -> BusyError (409 / 2003)
        #    and RUNNING + paused (stopped at node boundary) -> ConflictError (409 / 2002)
        s_service, s_tasks, _ = _make_service(HAPPY_RESPONSES, slow=True)
        s_task = await create_task(s_tasks)
        await s_service.execute(s_task.task_id)
        with pytest.raises(BusyError):
            await s_service.retry(s_task.task_id)
        await s_service.pause(s_task.task_id)
        await wait_until_paused(s_service, s_tasks, s_task.task_id)
        with pytest.raises(ConflictError, match="已暂停"):
            await s_service.retry(s_task.task_id)
        await s_service.resume(s_task.task_id)
        await wait_for_review_ready(s_service, s_tasks, s_task.task_id)

    asyncio.run(scenario())


def test_retry_concurrent_start_returns_busy_and_releases_lock_on_error(monkeypatch):
    """并发重跑返回 BusyError(2003)；落库失败时必须释放执行锁避免死锁。"""
    responses = [
        LLMError("LLM_REQUEST_FAILED", "首轮失败"),
        *RETRY_HAPPY_RESPONSES,
    ]
    service, tasks, _ = _make_service(responses, slow=True)

    async def scenario():
        created = await create_task(tasks)
        await service.execute(created.task_id)
        await service.wait_for_job(created.task_id)
        failed = await tasks.get_task(created.task_id)
        assert failed.task_status == TaskStatus.FAILED

        # Inject save_state failure once -> lock must be released in finally
        original_save = tasks.save_state
        boom = True

        async def flaky_save(state):
            nonlocal boom
            if boom:
                boom = False
                raise RuntimeError("transient db error")
            await original_save(state)

        monkeypatch.setattr(tasks, "save_state", flaky_save)
        with pytest.raises(RuntimeError, match="transient db error"):
            await service.retry(created.task_id)

        # Lock was released, so a subsequent retry succeeds and concurrent second retry raises BusyError
        await service.retry(created.task_id)
        with pytest.raises(BusyError):
            await service.retry(created.task_id)
        return await wait_for_review_ready(service, tasks, created.task_id)

    finished = asyncio.run(scenario())
    assert finished.task_status == TaskStatus.PENDING_REVIEW


# ---------------------------------------------------------------------------
# C-3: 人工修改过稿件的失败任务，按方案甲放行重跑并保留历史版本
# ---------------------------------------------------------------------------


def test_retry_after_manual_edit_failure_preserves_history_in_memory():
    """方案甲（内存存储）：人工编辑产生 v3 后核查失败 -> retry 放行 -> v3 历史只读可查，新产出 v4/v5 递增。"""
    responses = [
        # Round 1: v1 (draft) -> v2 (edit) -> PENDING_REVIEW
        *HAPPY_RESPONSES,
        # Manual edit -> v3 recheck fails at fact_checker
        LLMError("LLM_REQUEST_FAILED", "核查阶段网络中断"),
        # Retry -> v4 (draft) -> v5 (edit) -> PENDING_REVIEW
        *RETRY_HAPPY_RESPONSES,
    ]
    service, tasks, _ = _make_service(responses)

    async def scenario():
        created = await create_task(tasks)
        await service.execute(created.task_id)
        await wait_for_review_ready(service, tasks, created.task_id)

        manual_article = ArticleContent(
            title="人工修订标题 v3",
            content="人工编辑保存的正文内容，重跑后必须在版本历史中保持只读可查。",
        )
        await service.submit_manual_edit(
            created.task_id,
            article=manual_article,
            base_version=2,
            change_summary="人工定稿修订",
        )
        await service.wait_for_job(created.task_id)
        failed = await tasks.get_task(created.task_id)
        assert failed.task_status == TaskStatus.FAILED
        assert failed.article_version == 3

        await service.retry(created.task_id)
        finished = await wait_for_review_ready(service, tasks, created.task_id)
        versions = await tasks.list_article_versions(created.task_id)
        v3 = await tasks.get_article_version(created.task_id, 3)
        return finished, versions, v3, manual_article

    finished, versions, v3, manual_article = asyncio.run(scenario())

    assert finished.article_version == 5
    assert finished.edited_article is not None
    assert finished.edited_article.title == RETRY_EDIT["title"]
    assert finished.delivery_package is not None
    assert finished.delivery_package.article_version == 5
    assert [v.version_number for v in versions] == [1, 2, 3, 4, 5]
    assert v3.editor_name == "human"
    assert v3.title == manual_article.title
    assert v3.content == manual_article.content
    assert v3.change_summary == "人工定稿修订"


def test_retry_after_manual_edit_failure_preserves_history_and_event_seq_in_sqlite(
    tmp_path,
):
    """方案甲（SQLite 持久化）：验证人工编辑 v3 留存、v4/v5 递增、执行事件序号无冲突、报告按版本隔离。"""
    url = f"sqlite+aiosqlite:///{tmp_path / 'manual-retry.db'}"
    responses = [
        *HAPPY_RESPONSES,
        LLMError("LLM_REQUEST_FAILED", "核查阶段模型额度耗尽"),
        *RETRY_HAPPY_RESPONSES,
    ]

    async def scenario():
        factory = await init_db(url)
        try:
            store = SqlTaskStore(factory)
            reports = SqlReportStore(factory)
            service, tasks, _ = _make_service(responses, store=store, reports=reports)

            created = await create_task(tasks)
            await service.execute(created.task_id)
            await wait_for_review_ready(service, tasks, created.task_id)

            manual_article = ArticleContent(
                title="SQLite 人工修订标题 v3",
                content="SQLite 持久化的人工编辑正文，重跑后旧版本应完整可读且未被覆盖。",
            )
            await service.submit_manual_edit(
                created.task_id,
                article=manual_article,
                base_version=2,
                change_summary="SQLite 人工修改",
            )
            await service.wait_for_job(created.task_id)
            failed = await tasks.get_task(created.task_id)
            assert failed.task_status == TaskStatus.FAILED
            assert failed.article_version == 3

            await service.retry(created.task_id)
            finished = await wait_for_review_ready(service, tasks, created.task_id)

            versions = await tasks.list_article_versions(created.task_id)
            v3 = await tasks.get_article_version(created.task_id, 3)
            events = await service.list_events(created.task_id)
            fc_all = await service.list_fact_check_reports(created.task_id)
            fc_v5 = await service.list_fact_check_reports(created.task_id, version=5)
            return finished, versions, v3, events, fc_all, fc_v5, manual_article
        finally:
            await dispose_db()

    finished, versions, v3, events, fc_all, fc_v5, manual_article = asyncio.run(
        scenario()
    )

    assert finished.article_version == 5
    assert [v.version_number for v in versions] == [1, 2, 3, 4, 5]
    assert v3.editor_name == "human"
    assert v3.title == manual_article.title
    assert v3.content == manual_article.content
    # Seven original events, one manual recheck failure, one marker, and seven new events.
    assert len(events) == 16
    assert events[7].agent_name == AgentName.FACT_CHECKER
    assert events[7].status == AgentStatus.FAILED
    assert events[8].agent_name == AgentName.SYSTEM
    assert events[9].agent_name == AgentName.CHIEF_EDITOR
    assert events[9].output_summary == "采编计划已生成"
    assert {r.article_version for r in fc_all} == {2, 5}
    assert len(fc_v5) == 1
    assert fc_v5[0].report_id == finished.fact_check_report.report_id


def test_retry_waits_for_failing_job_lock_release_without_spurious_busy(monkeypatch):
    """任务刚落库 FAILED、旧协程尚在释放锁尾声时触发 retry，应平滑等待释锁而不误报 409 BusyError。"""
    responses = [
        LLMError("LLM_REQUEST_FAILED", "首轮失败"),
        *RETRY_HAPPY_RESPONSES,
    ]
    service, tasks, _ = _make_service(responses)

    async def scenario():
        releasing = asyncio.Event()
        allow_release = asyncio.Event()
        real_release = tasks.release_lock
        intercepted = False

        async def delayed_first_release(task_id, token):
            nonlocal intercepted
            if not intercepted:
                intercepted = True
                releasing.set()
                await allow_release.wait()
            await real_release(task_id, token)

        monkeypatch.setattr(tasks, "release_lock", delayed_first_release)

        created = await create_task(tasks)
        await service.execute(created.task_id)
        await asyncio.wait_for(releasing.wait(), timeout=5)

        # Store already shows FAILED, while old job is still finalizing lock release
        stored = await tasks.get_task(created.task_id)
        assert stored.task_status == TaskStatus.FAILED
        assert service.is_running(created.task_id)

        retry_call = asyncio.create_task(service.retry(created.task_id))
        await asyncio.sleep(0.02)
        allow_release.set()

        restarted = await retry_call
        assert restarted.task_status == TaskStatus.RUNNING
        assert restarted.current_stage == WorkflowStage.CHIEF_PLANNING
        return await wait_for_review_ready(service, tasks, created.task_id)

    finished = asyncio.run(scenario())
    assert finished.task_status == TaskStatus.PENDING_REVIEW
    assert finished.delivery_package is not None


def test_retry_same_process_after_mid_node_runtime_crash_restarts_from_planning(
    monkeypatch,
):
    """节点内未捕获异常崩溃（RUNTIME_ERROR，未走到 END）后，同进程 retry 仍须从 chief_planning 从头执行。"""
    responses = [
        PLAN,
        *RETRY_HAPPY_RESPONSES,
    ]
    store = InMemoryTaskStore()
    tasks = TaskService(store)
    llm = FakeLLM(responses)
    agents = create_default_agents(llm=llm, search=FakeSearch(default=[make_hit()]))
    workflow = NewsroomWorkflow(agents=agents)
    service = ExecutionService(tasks, workflow=workflow)

    real_reporter_run = agents.reporter.run
    crashed_once = False

    async def crash_once(payload):
        nonlocal crashed_once
        if not crashed_once:
            crashed_once = True
            raise RuntimeError("unexpected reporter crash")
        return await real_reporter_run(payload)

    monkeypatch.setattr(agents.reporter, "run", crash_once)

    async def scenario():
        created = await create_task(tasks)
        await service.execute(created.task_id)
        await service.wait_for_job(created.task_id)
        failed = await tasks.get_task(created.task_id)
        assert failed.task_status == TaskStatus.FAILED
        assert failed.error is not None
        assert failed.error.code == "RUNTIME_ERROR"
        assert failed.editorial_plan is not None
        assert len(failed.execution_logs) == 1

        restarted = await service.retry(created.task_id)
        assert restarted.task_status == TaskStatus.RUNNING
        assert restarted.current_stage == WorkflowStage.CHIEF_PLANNING
        assert restarted.editorial_plan is None

        finished = await wait_for_review_ready(service, tasks, created.task_id)
        events = await service.list_events(created.task_id)
        return finished, events

    finished, events = asyncio.run(scenario())
    assert finished.editorial_plan is not None
    assert finished.editorial_plan.topic_analysis == RETRY_PLAN["topic_analysis"]
    assert finished.article_version == 2
    assert finished.delivery_package is not None
    assert len(events) == 9
    assert events[1].agent_name == AgentName.SYSTEM
    assert events[2].agent_name == AgentName.CHIEF_EDITOR
    assert events[2].output_summary == "采编计划已生成"


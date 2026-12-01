"""Authenticate, assemble and persist reviews for the existing pilot workbench."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator
from starlette.responses import JSONResponse

from modules.content_studio.performance import LocalPerformanceStore, performance_targets
from modules.operations import OperationsPolicyError, PilotRunError
from modules.operations.expansion import ExpansionConflict, ExpansionStore, WEEK, build_assessment, rollout_stage, trial_scope, trial_window


_Text = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=500)]
_Percent = Annotated[int, Field(strict=True, ge=0, le=100)]
_PositivePercent = Annotated[int, Field(strict=True, ge=1, le=100)]
_Count = Annotated[int, Field(strict=True, ge=0, le=100_000)]
_Money = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]
_AccountCount = Annotated[int, Field(strict=True, ge=2, le=200)]
_PlatformCount = Annotated[int, Field(strict=True, ge=1, le=30)]


class _Command(BaseModel):
    model_config = ConfigDict(extra='forbid')
    command_id: UUID


class PlanCommand(_Command):
    next_accounts: _AccountCount
    next_platforms: _PlatformCount
    min_publish_pct: _PositivePercent
    min_translation_pct: _PositivePercent
    max_support_error_pct: _Percent
    currency: Annotated[str, StringConstraints(strict=True, pattern=r'^[A-Z]{3}$')]
    max_cost_minor: _Money
    max_review_minutes: _Count


class WeekCommand(_Command):
    replaces: UUID | None
    evidence_ref: _Text
    major_warning: StrictBool
    translation_checked: _Count
    translation_passed: _Count
    support_checked: _Count
    support_errors: _Count
    cost_minor: _Money
    review_minutes: _Count
    review_completed: StrictBool

    @model_validator(mode='after')
    def check_counts(self):
        if self.translation_passed > self.translation_checked or self.support_errors > self.support_checked:
            raise ValueError('通过数或误答数不能超过抽样总数')
        if not self.review_completed:
            raise ValueError('需完成本周政策、授权、事故、版权及反馈核对')
        return self


class DecisionCommand(_Command):
    expected_fingerprint: Annotated[str, StringConstraints(strict=True, pattern=r'^[a-f0-9]{64}$')]
    decision: Literal['go', 'hold', 'pause']
    reason: _Text
    follow_up: _Text
    controls_ref: _Text | None = None
    drill_ref: _Text | None = None
    controls_passed: StrictBool = False
    drills_passed: StrictBool = False


def _actor(request):
    user = getattr(request.state, 'console_user', None)
    if not user:
        raise HTTPException(401, detail={'message': '请使用认证工作台保存评审证据'})
    return user['id']


def _known_command(events, command, kind, slot, actor):
    identifier = str(command.command_id)
    for event in events:
        if event['id'] == identifier:
            if (event['kind'], event['slot'], event['actor_id'], event['payload']['command']) == (kind, slot, actor, command.model_dump(mode='json', exclude={'command_id'})):
                return event
            raise ExpansionConflict('操作标识已使用，请重新打开评审')
    return None


def install_expansion(app, state_path: Path, read_publications, *, respond, clock=lambda: datetime.now(timezone.utc)):
    router = APIRouter(prefix='/internal/operations/pilot-runs/{run_id}/expansion', include_in_schema=False)
    store = ExpansionStore(state_path.with_name('expansion-reviews.sqlite3'))

    @app.exception_handler(ExpansionConflict)
    async def conflict(request, exc):
        return JSONResponse({'detail': {'message': str(exc)}}, status_code=409)

    def get_run(run_id):
        try:
            return app.state.pilot_runs.get(run_id)
        except PilotRunError as exc:
            raise HTTPException(404, detail={'message': '找不到试点计划'}) from exc

    def assessment(run, events, now):
        try:
            state, receipts = read_publications()
            policy = app.state.operations_policy.get()
            accounts = state.get('accounts', [])
            targets = performance_targets(state, browser_receipts=receipts)
            plan = next((event['payload'] for event in events if event['kind'] == 'plan'), None)
            weeks = {event['slot']: {**event, 'payload': event['payload']['command']} for event in events if event['kind'] == 'week'}
            warning_events = [{'week': event['slot'], 'event_id': event['id'], 'evidence_ref': event['payload']['command']['evidence_ref']}
                              for event in events if event['kind'] == 'week' and event['payload']['command']['major_warning']]
            previous = next((event['id'] for event in reversed(events) if event['kind'] == 'decision'), None)
            observations = []
            window = trial_window(trial_scope(run))
            if window:
                start, end = window
                cutoff = min(now + timedelta(microseconds=1), end + WEEK)
                performance = LocalPerformanceStore(state_path.with_name('content-performance.sqlite3'))
                for key, platform in sorted({(target['account_id'], target['platform']) for target in targets
                                            if target['account_id'] in run['account_keys']}):
                    observations.extend(performance.account_observations(platform, key, start.isoformat(), cutoff.isoformat()))
            return build_assessment(run, plan, weeks, policy, accounts, receipts, targets, observations,
                                    now=now, previous_review=previous, warning_events=warning_events)
        except (OperationsPolicyError, sqlite3.Error, OSError, ValueError, AttributeError, TypeError, KeyError) as exc:
            raise HTTPException(503, detail={'message': '暂时无法完整读取运营证据，请稍后重试'}) from exc

    @router.get('')
    def get_expansion(run_id: str):
        run = get_run(run_id)
        with store.events(run['id']) as (_, events):
            evidence = assessment(run, events, clock())
            decisions = [event for event in reversed(events) if event['kind'] == 'decision']
            return respond({'assessment': evidence, 'decisions': decisions[:20]})

    @router.post('/plan')
    def plan_expansion(run_id: str, command: PlanCommand, request: Request):
        actor = _actor(request)
        run = get_run(run_id)
        now = clock()
        scope = trial_scope(run)
        window = trial_window(scope)
        payload = command.model_dump(mode='json', exclude={'command_id'})
        with store.events(run['id'], write=True) as (db, events):
            prior = _known_command(events, command, 'plan', 0, actor)
            if prior:
                return respond(prior)
            if any(event['kind'] == 'plan' for event in events) or not window or window[0] <= now or run['status'] != 'planned':
                raise ExpansionConflict('阈值须在四周试点开始前登记，已登记的阈值保留')
            state, _ = read_publications()
            keys = set(scope['account_keys'])
            matches = [row for row in state.get('accounts', []) if row.get('id') in keys]
            platforms = {row.get('platform') for row in matches}
            if (len(matches) != len(keys) or {row['id'] for row in matches} != keys
                    or not platforms or None in platforms or '' in platforms or '演示平台' in platforms
                    or not rollout_stage(len(keys), len(platforms), payload)):
                raise HTTPException(422, detail={'message': '请核对试点账号及阶段上限。单账号试点先扩到同平台 2–3 个账号'})
            return respond(store.append(db, run['id'], str(command.command_id), 'plan', 0,
                                        {'scope': scope, 'platforms': {row['id']: row['platform'] for row in matches},
                                         'thresholds': payload, 'command': payload, 'registered_by': actor}, actor, now))

    @router.post('/weeks/{number}')
    def record_week(run_id: str, number: int, command: WeekCommand, request: Request):
        actor = _actor(request)
        run = get_run(run_id)
        now = clock()
        payload = command.model_dump(mode='json', exclude={'command_id'})
        if not 1 <= number <= 4:
            raise HTTPException(422, detail={'message': '周次必须为 1–4'})
        with store.events(run['id'], write=True) as (db, events):
            prior = _known_command(events, command, 'week', number, actor)
            if prior:
                return respond(prior)
            plan = next((event['payload'] for event in events if event['kind'] == 'plan'), None)
            scope = trial_scope(run)
            window = trial_window(scope)
            if not plan or plan['scope'] != scope or not window or now < window[0] + number * WEEK:
                raise ExpansionConflict('该周尚未结束，或试点范围与预先登记不符')
            latest = next((event['id'] for event in reversed(events) if event['kind'] == 'week' and event['slot'] == number), None)
            if latest != payload['replaces']:
                raise ExpansionConflict('本周记录已变化，请刷新后重试')
            return respond(store.append(db, run['id'], str(command.command_id), 'week', number, {'command': payload}, actor, now))

    @router.post('/decisions')
    def decide(run_id: str, command: DecisionCommand, request: Request):
        actor = _actor(request)
        run = get_run(run_id)
        now = clock()
        with store.events(run['id'], write=True) as (db, events):
            prior = _known_command(events, command, 'decision', 0, actor)
            if prior:
                return respond(prior)
            evidence = assessment(run, events, now)
            if command.expected_fingerprint != evidence['fingerprint']:
                raise ExpansionConflict('评审证据已变化，请刷新后重新核对')
            if command.decision == 'go' and not (evidence['recommendation'] == 'ready' and command.controls_ref
                                                  and command.drill_ref and command.controls_passed and command.drills_passed):
                raise ExpansionConflict('批准需要全部门槛通过，并填写合规复核及安全演练证据')
            return respond(store.append(db, run['id'], str(command.command_id), 'decision', 0,
                                        {'command': command.model_dump(mode='json', exclude={'command_id'}), 'assessment': evidence}, actor, now))

    app.include_router(router)

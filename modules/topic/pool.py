"""Human-managed bilingual topic families bound to immutable source snapshots."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import re
import sqlite3
import unicodedata
from typing import Any, Mapping
from uuid import UUID, uuid4


REGIONS = frozenset({'CN', 'US', 'EU', 'GLOBAL'})
TARGET_LOCALES = frozenset({'zh-CN', 'en-US'})
SOURCE_STATUSES = frozenset({'captured', 'quarantined', 'usable'})
BLOCKED_RIGHTS = frozenset({'expired', 'revoked', 'complaint_hold'})


class TopicPoolError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _uuid(value: object, name: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', f'{name} must be a UUID') from exc


def _text(value: object, name: str, limit: int, *, optional: bool = False) -> str:
    if optional and value is None:
        return ''
    if not isinstance(value, str) or len(value.strip()) > limit or (not optional and not value.strip()):
        raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', f'{name} is invalid')
    return value.strip()


def _stamp(value: datetime | None = None) -> str:
    now = (value or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return now.isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def _hash(value: Any) -> str:
    return sha256(_canonical(value).encode('utf-8')).hexdigest()


def _topic_key(value: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


class TopicPoolService:
    """Persists cross-language editorial links in the C01 source-library database."""

    def __init__(self, source_library):
        self.library = source_library
        self.connection = source_library.connection
        self.lock = source_library.lock
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        if version != 3:
            raise TopicPoolError('TOPIC_POOL_MIGRATION_REQUIRED', '来源库需要先迁移到 v3')

    def _tenant(self, org_id: object) -> str:
        tenant = _uuid(org_id, 'org_id')
        if tenant != self.library.org_id:
            raise TopicPoolError('TENANT_SCOPE_VIOLATION', '主题系列不属于当前组织')
        return tenant

    @staticmethod
    def _actor(actor_id: object) -> str:
        return _uuid(actor_id, 'actor_id')

    @staticmethod
    def _command(key: object, actor: str, payload: Mapping[str, Any]) -> tuple[str, str]:
        if not isinstance(key, str) or not key.strip() or len(key.strip()) > 160:
            raise TopicPoolError('IDEMPOTENCY_KEY_REQUIRED', '请提供有效幂等键')
        return 'topic-pool:' + key.strip(), _hash({'actor_id': actor, 'payload': dict(payload)})

    def _prior(self, tenant: str, key: str, digest: str, actor: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            'SELECT payload_hash,actor_id,response FROM studio_topic_commands WHERE org_id=? AND idempotency_key=?',
            (tenant, key),
        ).fetchone()
        if row is None:
            return None
        if row['payload_hash'] != digest or row['actor_id'] != actor:
            raise TopicPoolError('IDEMPOTENCY_KEY_REUSED', '幂等键已用于另一身份或另一命令')
        return json.loads(row['response'])

    def _save_command(self, tenant: str, key: str, digest: str, actor: str, response: Mapping[str, Any]) -> None:
        self.connection.execute(
            'INSERT INTO studio_topic_commands VALUES(?,?,?,?,?,?)',
            (tenant, key, digest, actor, _canonical(dict(response)), _stamp()),
        )

    def _event(self, *, tenant: str, family_id: str | None, candidate_id: str | None,
               event_type: str, version: int, actor: str, trace: str, key: str,
               payload: Mapping[str, Any]) -> None:
        body = dict(payload)
        self.connection.execute(
            'INSERT INTO studio_topic_events VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
            (str(uuid4()), tenant, family_id, candidate_id, event_type, version, actor,
             trace, key, _stamp(), _hash(body), _canonical(body)),
        )

    def _trace(self, trace_id: object) -> str:
        return _text(trace_id, 'trace_id', 256)

    def _family_row(self, tenant: str, family_id: object):
        identity = _uuid(family_id, 'family_id')
        row = self.connection.execute(
            'SELECT * FROM studio_topic_families WHERE org_id=? AND id=?', (tenant, identity)
        ).fetchone()
        if row is None:
            raise TopicPoolError('TOPIC_FAMILY_NOT_FOUND', '主题系列不存在')
        return row

    def _candidate_row(self, tenant: str, candidate_id: object):
        identity = _uuid(candidate_id, 'candidate_id')
        row = self.connection.execute(
            'SELECT * FROM studio_topic_candidates WHERE org_id=? AND id=?', (tenant, identity)
        ).fetchone()
        if row is None:
            raise TopicPoolError('TOPIC_CANDIDATE_NOT_FOUND', '主题候选不存在')
        return row

    def get_candidate(self, *, org_id: object, candidate_id: object) -> dict[str, Any]:
        tenant = self._tenant(org_id)
        with self.lock:
            return self._candidate_projection(self._candidate_row(tenant, candidate_id))

    def get_family(self, *, org_id: object, family_id: object) -> dict[str, Any]:
        tenant = self._tenant(org_id)
        with self.lock:
            return self._family_projection(self._family_row(tenant, family_id))

    def evaluation_input(self, *, org_id: object, candidate_id: object) -> dict[str, Any]:
        """Return only current C01 metadata needed to create an auditable score input."""
        tenant = self._tenant(org_id)
        with self.lock:
            row = self._candidate_row(tenant, candidate_id)
            family = self._family_row(tenant, row['family_id'])
            candidate = self._candidate_projection(row)
            if family['status'] != 'active' or row['status'] != 'active':
                raise TopicPoolError('TOPIC_CANDIDATE_NOT_ACTIVE', '只有活动主题系列和候选可以进入新评估')
            current = self.connection.execute(
                'SELECT current_snapshot_id FROM sources WHERE org_id=? AND id=?', (tenant, row['source_id'])
            ).fetchone()
            if current is None or current['current_snapshot_id'] != row['snapshot_id']:
                raise TopicPoolError('TOPIC_SOURCE_NOT_CURRENT', '评估只能引用来源库当前快照')
            entry = self.library.get(row['snapshot_id'])
            material = entry['material']
            if not entry['material_available'] or not isinstance(material, dict):
                raise TopicPoolError('TOPIC_SOURCE_MATERIAL_REQUIRED', '来源快照缺少可校验的实际材料')
            rights = entry.get('rights_record') or {}
            effective = entry.get('effective_rights') or {}
            rights_status = rights.get('status', 'unknown')
            snapshot_status = entry['snapshot']['status']
            blocked = rights_status in BLOCKED_RIGHTS or snapshot_status in {'expired', 'revoked', 'blocked'}
            verified = rights_status == 'verified' and effective.get('status') == 'verified' and not blocked
            permitted = effective.get('permitted_use') if verified else None
            permitted = {'derivative': 'editorial', 'commercial': 'commercial', 'research': 'research'}.get(permitted, 'none')
            if blocked:
                signal_rights = 'restricted'
                permitted = 'none'
            elif verified:
                signal_rights = 'verified'
            else:
                signal_rights = 'unknown'
                permitted = 'none'
            evidence_ref = effective.get('terms_snapshot_hash') if verified else None
            license_ref = (effective.get('license_ref') or effective.get('contract_ref') or
                           next(iter(effective.get('evidence_object_refs') or []), None)) if verified else None
            return {
                'candidate': candidate,
                'source_type': 'manual',
                'source_ref': f"c03:{row['family_id']}:{row['id']}:r{row['revision']}",
                'captured_at': entry['snapshot'].get('captured_at') or entry['snapshot'].get('created_at'),
                'locale': material['language'], 'region': row['source_region'],
                'title': material['title'], 'summary': row['editorial_angle'],
                'usage_rights_status': signal_rights, 'terms_snapshot_ref': evidence_ref,
                'license_ref': license_ref, 'permitted_use': permitted, 'confidence': 0.5,
                'snapshot_status': snapshot_status,
                'current_rights_status': rights_status,
                'rights_evidence_present': bool(evidence_ref or license_ref),
            }

    def _source_projection(self, snapshot_id: str) -> dict[str, Any]:
        entry = self.library.get(snapshot_id)
        material = entry['material']
        if not entry['material_available'] or not isinstance(material, dict):
            raise TopicPoolError('TOPIC_SOURCE_MATERIAL_REQUIRED', '来源快照缺少可校验的实际材料')
        locale = material.get('language')
        if not isinstance(locale, str) or not re.fullmatch(r'[a-zA-Z]{2,3}(?:-[a-zA-Z0-9]{2,8})*', locale):
            raise TopicPoolError('TOPIC_SOURCE_LOCALE_UNSUPPORTED', '来源快照语言格式无效')
        primary = locale.split('-', 1)[0].lower()
        if primary not in {'zh', 'en'}:
            raise TopicPoolError('TOPIC_SOURCE_LOCALE_UNSUPPORTED', '双向选题池当前只接收中文或英文来源')
        rights_record = entry.get('rights_record') or {}
        rights_status = rights_record.get('status', 'unknown')
        snapshot_status = entry['snapshot']['status']
        can_add = snapshot_status in SOURCE_STATUSES and rights_status not in BLOCKED_RIGHTS
        return {
            'source_id': entry['source']['id'], 'snapshot_id': entry['snapshot']['id'],
            'snapshot_hash': entry['snapshot']['content_hash'], 'snapshot_status': snapshot_status,
            'source_locale': locale, 'source_language': primary,
            'rights_status': rights_status, 'can_add': can_add,
            'title': material.get('title', ''), 'author': material.get('author', ''),
            'source_url': entry['source'].get('canonical_url'), 'topics': material.get('topics', []),
        }

    def source_options(self, *, org_id: object, query: str = '', limit: int = 30, offset: int = 0) -> dict[str, Any]:
        tenant = self._tenant(org_id)
        if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or offset < 0:
            raise TopicPoolError('INVALID_TOPIC_POOL_QUERY', '分页参数无效')
        needle = _text(query, 'query', 200, optional=True).casefold()
        where = "s.org_id=? AND p.org_id=? AND p.id=s.current_snapshot_id AND p.status IN ('captured','quarantined','usable')"
        args: list[Any] = [tenant, tenant]
        if needle:
            where += " AND instr(lower(COALESCE(json_extract(m.material_json,'$.title'),'')||' '||COALESCE(json_extract(m.material_json,'$.author'),'')||' '||COALESCE(s.canonical_url,'')||' '||COALESCE(json_extract(m.material_json,'$.topics'),'')),?)>0"
            args.append(needle)
        where += " AND (lower(json_extract(m.material_json,'$.language'))='zh' OR lower(json_extract(m.material_json,'$.language')) LIKE 'zh-%' OR lower(json_extract(m.material_json,'$.language'))='en' OR lower(json_extract(m.material_json,'$.language')) LIKE 'en-%')"
        with self.lock:
            total = self.connection.execute(
                'SELECT COUNT(*) FROM sources s JOIN source_snapshots p ON p.source_id=s.id '
                'JOIN studio_source_materials m ON m.snapshot_id=p.id AND m.source_id=s.id WHERE ' + where,
                args,
            ).fetchone()[0]
            rows = self.connection.execute(
                'SELECT p.id FROM sources s JOIN source_snapshots p ON p.source_id=s.id '
                'JOIN studio_source_materials m ON m.snapshot_id=p.id AND m.source_id=s.id WHERE ' + where +
                ' ORDER BY p.created_at DESC,p.id LIMIT ? OFFSET ?', [*args, limit, offset],
            ).fetchall()
            items = [self._source_projection(row['id']) for row in rows]
        return {'items': items, 'total': total, 'offset': offset, 'limit': limit}

    def _candidate_projection(self, row) -> dict[str, Any]:
        source = self._source_projection(row['snapshot_id'])
        if source['snapshot_hash'] != row['snapshot_hash'] or source['source_id'] != row['source_id']:
            raise TopicPoolError('TOPIC_SOURCE_SNAPSHOT_CHANGED', '固定来源快照与候选记录不匹配')
        return {
            'id': row['id'], 'org_id': row['org_id'], 'family_id': row['family_id'],
            'source_id': row['source_id'], 'snapshot_id': row['snapshot_id'],
            'snapshot_hash': row['snapshot_hash'], 'source_locale': row['source_locale'],
            'source_region': row['source_region'], 'target_locale': row['target_locale'],
            'direction': row['direction'], 'editorial_angle': row['editorial_angle'],
            'status': row['status'], 'revision': row['revision'], 'created_by': row['created_by'],
            'created_at': row['created_at'], 'updated_by': row['updated_by'], 'updated_at': row['updated_at'],
            'archive_reason': row['archive_reason'], 'archived_by': row['archived_by'], 'archived_at': row['archived_at'],
            'source': {key: source[key] for key in ('snapshot_status', 'rights_status', 'title', 'author', 'source_url', 'topics')},
        }

    def _family_projection(self, row) -> dict[str, Any]:
        members = self.connection.execute(
            'SELECT * FROM studio_topic_candidates WHERE org_id=? AND family_id=? ORDER BY created_at,id',
            (row['org_id'], row['id']),
        ).fetchall()
        candidates = [self._candidate_projection(item) for item in members]
        directions = sorted({item['direction'] for item in candidates if item['status'] == 'active'})
        return {
            'id': row['id'], 'org_id': row['org_id'], 'canonical_topic': row['canonical_topic'],
            'notes': row['notes'], 'status': row['status'], 'revision': row['revision'],
            'created_by': row['created_by'], 'created_at': row['created_at'],
            'updated_by': row['updated_by'], 'updated_at': row['updated_at'],
            'directions': directions, 'bidirectional': directions == ['en_to_zh', 'zh_to_en'],
            'candidate_count': len(candidates), 'candidates': candidates,
        }

    def list_families(self, *, org_id: object, direction: str | None = None, status: str = 'active',
                      query: str = '', limit: int = 30, offset: int = 0) -> dict[str, Any]:
        tenant = self._tenant(org_id)
        if (direction is not None and (not isinstance(direction, str) or direction not in {'zh_to_en', 'en_to_zh'})) or not isinstance(status, str) or status not in {'active', 'archived', 'all'}:
            raise TopicPoolError('INVALID_TOPIC_POOL_QUERY', '方向或状态筛选无效')
        if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or offset < 0:
            raise TopicPoolError('INVALID_TOPIC_POOL_QUERY', '分页参数无效')
        needle = _text(query, 'query', 200, optional=True).casefold()
        where = 'org_id=?'
        args: list[Any] = [tenant]
        if status != 'all':
            where += ' AND status=?'
            args.append(status)
        if needle:
            where += ' AND instr(lower(canonical_topic||\' \'||notes),?)>0'
            args.append(needle)
        if direction:
            where += ' AND EXISTS (SELECT 1 FROM studio_topic_candidates c WHERE c.org_id=studio_topic_families.org_id '
            where += 'AND c.family_id=studio_topic_families.id AND c.status=\'active\' AND c.direction=?)'
            args.append(direction)
        with self.lock:
            total = self.connection.execute('SELECT COUNT(*) FROM studio_topic_families WHERE ' + where, args).fetchone()[0]
            rows = self.connection.execute(
                'SELECT * FROM studio_topic_families WHERE ' + where + ' ORDER BY updated_at DESC,id LIMIT ? OFFSET ?',
                [*args, limit, offset],
            ).fetchall()
            items = [self._family_projection(row) for row in rows]
        return {'items': items, 'total': total, 'offset': offset, 'limit': limit}

    def create_family(self, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                      trace_id: object, idempotency_key: object) -> dict[str, Any]:
        if not isinstance(command, Mapping) or set(command) - {'canonical_topic', 'notes'}:
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '主题系列命令包含未知字段')
        tenant, actor, trace = self._tenant(org_id), self._actor(actor_id), self._trace(trace_id)
        title = _text(command.get('canonical_topic'), 'canonical_topic', 300)
        notes = _text(command.get('notes', ''), 'notes', 2048, optional=True)
        topic_key = _topic_key(title)
        payload = {'operation': 'family.create', 'canonical_topic': title, 'notes': notes}
        key, digest = self._command(idempotency_key, actor, payload)
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior = self._prior(tenant, key, digest, actor)
                if prior:
                    result = self._family_projection(self._family_row(tenant, prior['family_id']))
                    self.connection.commit()
                    return result
                now, identity = _stamp(), str(uuid4())
                self.connection.execute(
                    'INSERT INTO studio_topic_families VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (identity, tenant, topic_key, title, notes, 'active', 1, actor, now, actor, now),
                )
                self._event(tenant=tenant, family_id=identity, candidate_id=None, event_type='topic.family.created',
                            version=1, actor=actor, trace=trace, key=key,
                            payload={'family_id': identity, 'canonical_topic': title, 'notes': notes})
                self._save_command(tenant, key, digest, actor, {'family_id': identity})
                result = self._family_projection(self._family_row(tenant, identity))
                self.connection.commit()
                return result
            except sqlite3.IntegrityError as exc:
                self.connection.rollback()
                raise TopicPoolError('TOPIC_FAMILY_EXISTS', '同名主题系列已存在，请选择该系列') from exc
            except Exception:
                self.connection.rollback()
                raise

    def update_family(self, family_id: object, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                      trace_id: object, idempotency_key: object) -> dict[str, Any]:
        allowed = {'canonical_topic', 'notes', 'status', 'expected_revision'}
        if not isinstance(command, Mapping) or set(command) - allowed or 'expected_revision' not in command:
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '主题系列更新命令无效')
        tenant, actor, trace = self._tenant(org_id), self._actor(actor_id), self._trace(trace_id)
        identity = _uuid(family_id, 'family_id')
        title = _text(command.get('canonical_topic'), 'canonical_topic', 300)
        notes = _text(command.get('notes', ''), 'notes', 2048, optional=True)
        status = command.get('status', 'active')
        revision = command['expected_revision']
        if not isinstance(status, str) or status not in {'active', 'archived'} or type(revision) is not int or revision < 1:
            raise TopicPoolError('VERSION_CONFLICT', '系列状态或版本无效')
        payload = {'operation': 'family.update', 'family_id': identity, 'canonical_topic': title,
                   'notes': notes, 'status': status, 'expected_revision': revision}
        key, digest = self._command(idempotency_key, actor, payload)
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior = self._prior(tenant, key, digest, actor)
                if prior:
                    result = self._family_projection(self._family_row(tenant, prior['family_id']))
                    self.connection.commit()
                    return result
                row = self._family_row(tenant, identity)
                if row['revision'] != revision:
                    raise TopicPoolError('VERSION_CONFLICT', '主题系列已被其他窗口更新')
                next_revision, now = revision + 1, _stamp()
                self.connection.execute(
                    'UPDATE studio_topic_families SET topic_key=?,canonical_topic=?,notes=?,status=?,revision=?,updated_by=?,updated_at=? '
                    'WHERE org_id=? AND id=? AND revision=?',
                    (_topic_key(title), title, notes, status, next_revision, actor, now, tenant, identity, revision),
                )
                self._event(tenant=tenant, family_id=identity, candidate_id=None, event_type='topic.family.updated',
                            version=next_revision, actor=actor, trace=trace, key=key,
                            payload={'family_id': identity, 'canonical_topic': title, 'status': status,
                                     'revision': next_revision})
                self._save_command(tenant, key, digest, actor, {'family_id': identity})
                result = self._family_projection(self._family_row(tenant, identity))
                self.connection.commit()
                return result
            except sqlite3.IntegrityError as exc:
                self.connection.rollback()
                raise TopicPoolError('TOPIC_FAMILY_EXISTS', '同名主题系列已存在，请选择该系列') from exc
            except Exception:
                self.connection.rollback()
                raise

    def add_candidate(self, family_id: object, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                      trace_id: object, idempotency_key: object) -> dict[str, Any]:
        allowed = {'snapshot_id', 'source_region', 'target_locale', 'editorial_angle'}
        if not isinstance(command, Mapping) or set(command) != allowed:
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '候选必须包含来源快照、来源地区、目标语言和原创切入角度')
        tenant, actor, trace = self._tenant(org_id), self._actor(actor_id), self._trace(trace_id)
        family = _uuid(family_id, 'family_id')
        snapshot_id = _uuid(command['snapshot_id'], 'snapshot_id')
        region = command['source_region']
        target = command['target_locale']
        angle = _text(command['editorial_angle'], 'editorial_angle', 2000)
        if not isinstance(region, str) or region not in REGIONS or not isinstance(target, str) or target not in TARGET_LOCALES:
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '来源地区或目标语言无效')
        payload = {'operation': 'candidate.add', 'family_id': family, 'snapshot_id': snapshot_id,
                   'source_region': region, 'target_locale': target, 'editorial_angle': angle}
        key, digest = self._command(idempotency_key, actor, payload)
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior = self._prior(tenant, key, digest, actor)
                if prior:
                    result = self._candidate_projection(self._candidate_row(tenant, prior['candidate_id']))
                    self.connection.commit()
                    return result
                family_row = self._family_row(tenant, family)
                if family_row['status'] != 'active':
                    raise TopicPoolError('TOPIC_FAMILY_ARCHIVED', '已归档系列不能加入候选')
                source = self._source_projection(snapshot_id)
                if not source['can_add']:
                    raise TopicPoolError('TOPIC_SOURCE_NOT_ELIGIBLE', '当前来源状态或权利状态不允许加入新候选')
                current = self.connection.execute(
                    'SELECT current_snapshot_id FROM sources WHERE org_id=? AND id=?',
                    (tenant, source['source_id']),
                ).fetchone()
                if current is None or current['current_snapshot_id'] != snapshot_id:
                    raise TopicPoolError('TOPIC_SOURCE_NOT_CURRENT', '只能从来源库当前快照加入候选')
                source_language = source['source_locale'].split('-', 1)[0].lower()
                expected_target = 'en-US' if source_language == 'zh' else 'zh-CN'
                if target != expected_target:
                    raise TopicPoolError('TOPIC_DIRECTION_INVALID', '目标语言必须与来源语言相反')
                duplicate = self.connection.execute(
                    'SELECT id FROM studio_topic_candidates WHERE org_id=? AND family_id=? AND snapshot_id=? AND target_locale=?',
                    (tenant, family, snapshot_id, target),
                ).fetchone()
                if duplicate:
                    raise TopicPoolError('TOPIC_CANDIDATE_EXISTS', '该快照已在此系列与方向中登记')
                identity, now = str(uuid4()), _stamp()
                direction = 'zh_to_en' if source_language == 'zh' else 'en_to_zh'
                self.connection.execute(
                    'INSERT INTO studio_topic_candidates '
                    '(id,org_id,family_id,source_id,snapshot_id,snapshot_hash,source_locale,source_region,target_locale,direction,'
                    'editorial_angle,status,revision,created_by,created_at,updated_by,updated_at,archive_reason,archived_by,archived_at) '
                    'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (identity, tenant, family, source['source_id'], snapshot_id, source['snapshot_hash'],
                     source['source_locale'], region, target, direction, angle, 'active', 1, actor, now,
                     actor, now, None, None, None),
                )
                self._event(tenant=tenant, family_id=None, candidate_id=identity, event_type='topic.candidate.added',
                            version=1, actor=actor, trace=trace, key=key,
                            payload={'candidate_id': identity, 'family_id': family, 'snapshot_id': snapshot_id,
                                     'snapshot_hash': source['snapshot_hash'], 'direction': direction})
                self._save_command(tenant, key, digest, actor, {'candidate_id': identity})
                result = self._candidate_projection(self._candidate_row(tenant, identity))
                self.connection.commit()
                return result
            except sqlite3.IntegrityError as exc:
                self.connection.rollback()
                raise TopicPoolError('TOPIC_CANDIDATE_EXISTS', '该快照已在此系列与方向中登记') from exc
            except Exception:
                self.connection.rollback()
                raise

    def update_candidate(self, candidate_id: object, command: Mapping[str, Any], *, org_id: object, actor_id: object,
                         trace_id: object, idempotency_key: object) -> dict[str, Any]:
        allowed = {'source_region', 'target_locale', 'editorial_angle', 'expected_revision'}
        if not isinstance(command, Mapping) or set(command) - allowed or not {'source_region', 'target_locale', 'editorial_angle', 'expected_revision'} <= set(command):
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '候选更新命令无效')
        tenant, actor, trace = self._tenant(org_id), self._actor(actor_id), self._trace(trace_id)
        identity = _uuid(candidate_id, 'candidate_id')
        region, target = command['source_region'], command['target_locale']
        angle = _text(command['editorial_angle'], 'editorial_angle', 2000)
        revision = command['expected_revision']
        if (not isinstance(region, str) or region not in REGIONS or not isinstance(target, str)
                or target not in TARGET_LOCALES or type(revision) is not int or revision < 1):
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '来源地区、目标语言或版本无效')
        payload = {'operation': 'candidate.update', 'candidate_id': identity, 'source_region': region,
                   'target_locale': target, 'editorial_angle': angle, 'expected_revision': revision}
        key, digest = self._command(idempotency_key, actor, payload)
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior = self._prior(tenant, key, digest, actor)
                if prior:
                    result = self._candidate_projection(self._candidate_row(tenant, prior['candidate_id']))
                    self.connection.commit()
                    return result
                row = self._candidate_row(tenant, identity)
                if row['status'] != 'active' or row['revision'] != revision:
                    raise TopicPoolError('VERSION_CONFLICT', '候选已归档或被其他窗口更新')
                source_language = row['source_locale'].split('-', 1)[0].lower()
                expected_target = 'en-US' if source_language == 'zh' else 'zh-CN'
                if target != expected_target:
                    raise TopicPoolError('TOPIC_DIRECTION_INVALID', '目标语言必须与来源语言相反')
                next_revision, now = revision + 1, _stamp()
                self.connection.execute(
                    'UPDATE studio_topic_candidates SET source_region=?,target_locale=?,editorial_angle=?,revision=?,updated_by=?,updated_at=? '
                    'WHERE org_id=? AND id=? AND revision=?',
                    (region, target, angle, next_revision, actor, now, tenant, identity, revision),
                )
                self._event(tenant=tenant, family_id=None, candidate_id=identity, event_type='topic.candidate.updated',
                            version=next_revision, actor=actor, trace=trace, key=key,
                            payload={'candidate_id': identity, 'source_region': region, 'target_locale': target,
                                     'editorial_angle': angle, 'revision': next_revision})
                self._save_command(tenant, key, digest, actor, {'candidate_id': identity})
                result = self._candidate_projection(self._candidate_row(tenant, identity))
                self.connection.commit()
                return result
            except sqlite3.IntegrityError as exc:
                self.connection.rollback()
                raise TopicPoolError('TOPIC_CANDIDATE_EXISTS', '该快照已在此系列与方向中登记') from exc
            except Exception:
                self.connection.rollback()
                raise

    def archive_candidate(self, candidate_id: object, command: Mapping[str, Any], *, org_id: object,
                          actor_id: object, trace_id: object, idempotency_key: object) -> dict[str, Any]:
        if not isinstance(command, Mapping) or set(command) != {'reason', 'expected_revision'}:
            raise TopicPoolError('INVALID_TOPIC_POOL_COMMAND', '归档命令需要原因和 expected_revision')
        tenant, actor, trace = self._tenant(org_id), self._actor(actor_id), self._trace(trace_id)
        identity = _uuid(candidate_id, 'candidate_id')
        reason = _text(command['reason'], 'reason', 2048)
        revision = command['expected_revision']
        if type(revision) is not int or revision < 1:
            raise TopicPoolError('VERSION_CONFLICT', 'expected_revision 无效')
        payload = {'operation': 'candidate.archive', 'candidate_id': identity,
                   'reason': reason, 'expected_revision': revision}
        key, digest = self._command(idempotency_key, actor, payload)
        with self.lock:
            self.connection.execute('BEGIN IMMEDIATE')
            try:
                prior = self._prior(tenant, key, digest, actor)
                if prior:
                    result = self._candidate_projection(self._candidate_row(tenant, prior['candidate_id']))
                    self.connection.commit()
                    return result
                row = self._candidate_row(tenant, identity)
                if row['status'] != 'active' or row['revision'] != revision:
                    raise TopicPoolError('VERSION_CONFLICT', '候选已归档或被其他窗口更新')
                next_revision, now = revision + 1, _stamp()
                self.connection.execute(
                    "UPDATE studio_topic_candidates SET status='archived',revision=?,updated_by=?,updated_at=?,archive_reason=?,archived_by=?,archived_at=? "
                    'WHERE org_id=? AND id=? AND revision=?',
                    (next_revision, actor, now, reason, actor, now, tenant, identity, revision),
                )
                self._event(tenant=tenant, family_id=None, candidate_id=identity, event_type='topic.candidate.archived',
                            version=next_revision, actor=actor, trace=trace, key=key,
                            payload={'candidate_id': identity, 'reason': reason, 'revision': next_revision})
                self._save_command(tenant, key, digest, actor, {'candidate_id': identity})
                result = self._candidate_projection(self._candidate_row(tenant, identity))
                self.connection.commit()
                return result
            except Exception:
                self.connection.rollback()
                raise

    def events(self, *, org_id: object) -> tuple[dict[str, Any], ...]:
        tenant = self._tenant(org_id)
        with self.lock:
            rows = self.connection.execute(
                'SELECT * FROM studio_topic_events WHERE org_id=? ORDER BY occurred_at,event_id', (tenant,)
            ).fetchall()
            return tuple({**dict(row), 'payload': json.loads(row['payload'])} for row in rows)

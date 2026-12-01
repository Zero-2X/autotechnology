"""Project-scoped, immutable text deliveries for the partner workspace."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3


class CollaborationError(ValueError):
    def __init__(self, code, message, status=409):
        super().__init__(message)
        self.code, self.status = code, status


class CollaborationStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS collaboration_projects (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, owner_id TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS collaboration_membership_events (
                    sequence INTEGER PRIMARY KEY, project_id TEXT NOT NULL REFERENCES collaboration_projects(id),
                    member_id TEXT NOT NULL, role TEXT CHECK(role IN ('creator', 'client')),
                    actor_id TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS collaboration_membership_lookup
                    ON collaboration_membership_events(member_id, project_id, sequence DESC);
                CREATE TABLE IF NOT EXISTS collaboration_versions (
                    project_id TEXT NOT NULL REFERENCES collaboration_projects(id),
                    delivery_id TEXT NOT NULL, version INTEGER NOT NULL, title TEXT NOT NULL,
                    body TEXT NOT NULL, shared_by TEXT NOT NULL, created_at TEXT NOT NULL,
                    PRIMARY KEY(project_id, delivery_id, version)
                );
                CREATE TABLE IF NOT EXISTS collaboration_feedback (
                    project_id TEXT NOT NULL, delivery_id TEXT NOT NULL, version INTEGER NOT NULL,
                    actor_id TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('proposal', 'approved', 'changes_requested')),
                    note TEXT NOT NULL, created_at TEXT NOT NULL,
                    PRIMARY KEY(project_id, delivery_id, version, actor_id),
                    FOREIGN KEY(project_id, delivery_id, version)
                        REFERENCES collaboration_versions(project_id, delivery_id, version)
                );
                COMMIT;
            """)

    @contextmanager
    def _db(self, *, write=False):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            yield db

    def create_project(self, project_id, name, actor_id):
        with self._db(write=True) as db:
            db.execute('INSERT OR IGNORE INTO collaboration_projects VALUES(?,?,?,?)',
                       (project_id, name, actor_id, self._now()))
            row = self._project(db, project_id)
            if (row['name'], row['owner_id']) != (name, actor_id):
                raise CollaborationError('PROJECT_CONFLICT', '项目标识已使用')
            return {'id': row['id'], 'name': row['name']}

    def set_membership(self, project_id, member_id, role, expected_version, actor_id):
        with self._db(write=True) as db:
            self._project(db, project_id)
            previous = self._membership(db, project_id, member_id)
            version = previous['sequence'] if previous else 0
            if (previous['role'] if previous else None) != role:
                if version != expected_version:
                    raise CollaborationError('MEMBERSHIP_CONFLICT', '项目授权已变化，请刷新后重试')
                version = db.execute(
                    'INSERT INTO collaboration_membership_events(project_id,member_id,role,actor_id,created_at) VALUES(?,?,?,?,?)',
                    (project_id, member_id, role, actor_id, self._now())).lastrowid
            return {'member_id': member_id, 'role': role, 'version': version}

    def projects(self, member_id=None):
        with self._db() as db:
            if member_id is None:
                return [dict(row) for row in db.execute('SELECT id,name FROM collaboration_projects ORDER BY name,id')]
            return [dict(row) for row in db.execute("""
                SELECT p.id,p.name,m.role FROM collaboration_projects p
                JOIN collaboration_membership_events m ON m.project_id=p.id
                WHERE m.member_id=? AND m.role IS NOT NULL AND m.sequence=(
                    SELECT max(sequence) FROM collaboration_membership_events
                    WHERE project_id=p.id AND member_id=m.member_id
                ) ORDER BY p.name,p.id
            """, (member_id,))]

    def project(self, project_id, member_id=None):
        with self._db() as db:
            role = self._authorize(db, project_id, member_id)
            project = self._project(db, project_id)
            deliveries = [dict(row) for row in db.execute("""
                SELECT delivery_id,version,title,created_at FROM collaboration_versions v
                WHERE v.project_id=? AND v.version=(
                    SELECT max(version) FROM collaboration_versions
                    WHERE project_id=v.project_id AND delivery_id=v.delivery_id
                ) ORDER BY created_at DESC,delivery_id
            """, (project_id,))]
            result = {'id': project_id, 'name': project['name'], 'role': role, 'deliveries': deliveries}
            if member_id is None:
                result['members'] = [dict(row) for row in db.execute("""
                    SELECT m.member_id,m.role,m.sequence AS version FROM collaboration_membership_events m
                    WHERE m.project_id=? AND m.sequence=(
                        SELECT max(sequence) FROM collaboration_membership_events
                        WHERE project_id=m.project_id AND member_id=m.member_id
                    ) ORDER BY m.member_id
                """, (project_id,))]
            return result

    def share(self, project_id, delivery_id, expected_version, title, body, actor_id):
        version = expected_version + 1
        with self._db(write=True) as db:
            self._project(db, project_id)
            prior = self._version(db, project_id, delivery_id, version)
            if prior and (prior['title'], prior['body'], prior['shared_by']) == (title, body, actor_id):
                return {'delivery_id': delivery_id, 'version': version}
            self._require_current(db, project_id, delivery_id, expected_version)
            db.execute('INSERT INTO collaboration_versions VALUES(?,?,?,?,?,?,?)',
                       (project_id, delivery_id, version, title, body, actor_id, self._now()))
            return {'delivery_id': delivery_id, 'version': version}

    def delivery(self, project_id, delivery_id, version, member_id=None):
        with self._db() as db:
            self._authorize(db, project_id, member_id)
            row = self._version(db, project_id, delivery_id, version)
            if not row:
                raise CollaborationError('DELIVERY_NOT_FOUND', '找不到共享版本', 404)
            columns = 'kind,note,created_at' if member_id is not None else 'kind,note,created_at,actor_id'
            result = {key: row[key] for key in ('delivery_id', 'version', 'title', 'body', 'created_at')}
            result['feedback'] = [dict(item) for item in db.execute(
                f'SELECT {columns} FROM collaboration_feedback WHERE project_id=? AND delivery_id=? AND version=? '
                'ORDER BY created_at,actor_id', (project_id, delivery_id, version))]
            return result

    def feedback(self, project_id, delivery_id, version, kind, note, actor_id):
        with self._db(write=True) as db:
            role = self._authorize(db, project_id, actor_id)
            if role != ('creator' if kind == 'proposal' else 'client'):
                raise CollaborationError('FEEDBACK_FORBIDDEN', '当前项目角色不能提交此反馈', 403)
            if not self._version(db, project_id, delivery_id, version):
                raise CollaborationError('DELIVERY_NOT_FOUND', '找不到共享版本', 404)
            self._require_current(db, project_id, delivery_id, version)
            params = (project_id, delivery_id, version, actor_id)
            row = db.execute(
                'SELECT kind,note,created_at FROM collaboration_feedback '
                'WHERE project_id=? AND delivery_id=? AND version=? AND actor_id=?', params).fetchone()
            if row:
                if (row['kind'], row['note']) == (kind, note):
                    return dict(row)
                raise CollaborationError('FEEDBACK_EXISTS', '该版本已经保存你的反馈')
            result = {'kind': kind, 'note': note, 'created_at': self._now()}
            db.execute('INSERT INTO collaboration_feedback VALUES(?,?,?,?,?,?,?)',
                       (*params, kind, note, result['created_at']))
            return result

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _project(db, project_id):
        row = db.execute('SELECT * FROM collaboration_projects WHERE id=?', (project_id,)).fetchone()
        if row is None:
            raise CollaborationError('PROJECT_NOT_FOUND', '找不到合作项目', 404)
        return row

    @staticmethod
    def _membership(db, project_id, member_id):
        return db.execute('SELECT role,sequence FROM collaboration_membership_events WHERE project_id=? AND member_id=? '
                          'ORDER BY sequence DESC LIMIT 1', (project_id, member_id)).fetchone()

    def _authorize(self, db, project_id, member_id):
        if member_id is None:
            return None
        membership = self._membership(db, project_id, member_id)
        if not membership or membership['role'] is None:
            raise CollaborationError('PROJECT_NOT_FOUND', '找不到合作项目', 404)
        return membership['role']

    @staticmethod
    def _version(db, project_id, delivery_id, version):
        return db.execute('SELECT * FROM collaboration_versions WHERE project_id=? AND delivery_id=? AND version=?',
                          (project_id, delivery_id, version)).fetchone()

    @staticmethod
    def _require_current(db, project_id, delivery_id, expected):
        current = db.execute('SELECT coalesce(max(version),0) FROM collaboration_versions WHERE project_id=? AND delivery_id=?',
                             (project_id, delivery_id)).fetchone()[0]
        if current != expected:
            raise CollaborationError('VERSION_CONFLICT', '共享版本已变化，请刷新后重试')

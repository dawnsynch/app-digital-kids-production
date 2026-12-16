#!/usr/bin/env python3
"""Safely migrate an explicit SQLite snapshot into an empty PostgreSQL schema."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    MetaData,
    Numeric,
    create_engine,
    func,
    inspect,
    select,
    text,
)
from sqlalchemy.engine import URL, Connection, Engine, make_url

REPO_ROOT = Path(__file__).resolve().parents[1]
ACTIVE_SQLITE = (REPO_ROOT / "data" / "digital_kids_assistant.db").resolve()
ALEMBIC_TABLE = "alembic_version"
DISPOSABLE_PREFIX = "digital_kids_test_"
BATCH_SIZE = 500


def _safe_target_url(value: str) -> URL:
    url = make_url(value)
    if not url.drivername.startswith("postgresql"):
        raise SystemExit("Target must be an explicit PostgreSQL connection URL")
    if url.host not in {"127.0.0.1", "localhost", "postgres"}:
        raise SystemExit("Rehearsal targets are restricted to an approved local PostgreSQL host")
    if not (url.database or "").startswith(DISPOSABLE_PREFIX):
        raise SystemExit(f"Rehearsal database names must start with {DISPOSABLE_PREFIX}")
    return url


def _safe_source(value: Path) -> Path:
    source = value.expanduser().resolve()
    configured_active = Path(os.environ.get("ACTIVE_SQLITE_PATH", ACTIVE_SQLITE)).expanduser().resolve()
    if source in {ACTIVE_SQLITE, configured_active}:
        raise SystemExit("Refusing to use the active SQLite database; provide a verified snapshot")
    if not source.is_file():
        raise SystemExit(f"SQLite snapshot does not exist: {source}")
    return source


def _head_revision() -> str:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "heads"], cwd=REPO_ROOT,
        check=True, capture_output=True, text=True,
    )
    heads = [line.split()[0] for line in result.stdout.splitlines() if line.strip()]
    if len(heads) != 1:
        raise SystemExit(f"Expected one Alembic head, found: {heads}")
    return heads[0]


def _sqlite_revision(path: Path) -> str | None:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='alembic_version'"
        ).fetchone()
        return connection.execute("SELECT version_num FROM alembic_version").fetchone()[0] if exists else None
    finally:
        connection.close()


def _upgrade_snapshot(source: Path, report_dir: Path, head: str) -> tuple[Path, str | None]:
    before = _sqlite_revision(source)
    work = report_dir / "upgraded-source.db"
    if work.exists():
        raise SystemExit(f"Refusing to overwrite migration work file: {work}")
    shutil.copy2(source, work)
    work.chmod(0o600)
    environment = os.environ.copy()
    environment.update({
        "APP_ENV": "test",
        "DATABASE_URL": f"sqlite:///{work}",
        "JWT_SECRET_KEY": "migration-rehearsal-only",
        "MOCK_AI_MODE": "true",
        "OPENAI_API_KEY": "",
    })
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", head], cwd=REPO_ROOT,
        env=environment, check=True,
    )
    if _sqlite_revision(work) != head:
        raise SystemExit("Copied SQLite source did not reach the accepted Alembic head")
    return work, before


def _target_revision(connection: Connection) -> str | None:
    if ALEMBIC_TABLE not in inspect(connection).get_table_names():
        return None
    return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()


def _assert_empty_target(connection: Connection, metadata: MetaData) -> None:
    populated = []
    for table in metadata.sorted_tables:
        if table.name == ALEMBIC_TABLE:
            continue
        if connection.scalar(select(func.count()).select_from(table)):
            populated.append(table.name)
    if populated:
        raise SystemExit(f"Target is not empty; refusing an uncontrolled merge: {', '.join(populated)}")


def _normalize_value(value: Any, target_type: Any) -> Any:
    if value is None:
        return None
    if isinstance(target_type, Boolean):
        return bool(value)
    if isinstance(target_type, DateTime) and isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    if isinstance(target_type, Numeric) and not isinstance(value, Decimal):
        return Decimal(str(value))
    return value


def _transfer(source_engine: Engine, target_engine: Engine, head: str) -> dict[str, Any]:
    source_meta, target_meta = MetaData(), MetaData()
    source_meta.reflect(bind=source_engine)
    target_meta.reflect(bind=target_engine)
    source_names = set(source_meta.tables) - {ALEMBIC_TABLE}
    target_names = set(target_meta.tables) - {ALEMBIC_TABLE}
    if source_names != target_names:
        raise SystemExit(
            "Source and target table sets differ: "
            f"missing_in_target={sorted(source_names - target_names)}, "
            f"missing_in_source={sorted(target_names - source_names)}"
        )
    counts: dict[str, int] = {}
    with source_engine.connect() as source, target_engine.begin() as target:
        if _target_revision(target) != head:
            raise SystemExit("PostgreSQL target is not at the accepted Alembic head")
        _assert_empty_target(target, target_meta)
        sorted_tables = [table for table in target_meta.sorted_tables if table.name != ALEMBIC_TABLE]
        by_name = {table.name: table for table in sorted_tables}
        ordered_tables = [by_name[name] for name in ("users", "students") if name in by_name]
        ordered_tables.extend(table for table in sorted_tables if table.name not in {"users", "students"})
        deferred_user_student_links: list[tuple[int, int]] = []
        for target_table in ordered_tables:
            if target_table.name == ALEMBIC_TABLE:
                continue
            source_table = source_meta.tables[target_table.name]
            result = source.execute(select(source_table).order_by(*source_table.primary_key.columns))
            count = 0
            while rows := result.mappings().fetchmany(BATCH_SIZE):
                payload = []
                for row in rows:
                    item = {
                        column.name: _normalize_value(row[column.name], column.type)
                        for column in target_table.columns
                    }
                    if target_table.name == "users" and item.get("student_id") is not None:
                        deferred_user_student_links.append((int(item["id"]), int(item["student_id"])))
                        item["student_id"] = None
                    payload.append(item)
                target.execute(target_table.insert(), payload)
                count += len(payload)
            counts[target_table.name] = count
        if deferred_user_student_links:
            users = target_meta.tables["users"]
            for user_id, student_id in deferred_user_student_links:
                target.execute(users.update().where(users.c.id == user_id).values(student_id=student_id))
        for table in target_meta.sorted_tables:
            if table.name == ALEMBIC_TABLE or len(table.primary_key.columns) != 1:
                continue
            column = next(iter(table.primary_key.columns))
            sequence = target.scalar(
                text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                {"table_name": table.name, "column_name": column.name},
            )
            if sequence:
                maximum = target.scalar(select(func.max(column)))
                target.execute(
                    text("SELECT setval(CAST(:sequence AS regclass), :value, :called)"),
                    {"sequence": sequence, "value": max(int(maximum or 0), 1), "called": maximum is not None},
                )
    return counts


def _json_value(value: Any) -> Any:
    if isinstance(value, datetime):
        normalized = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return normalized.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, bytes):
        return value.hex()
    return value


def _table_fingerprint(connection: Connection, table: Any) -> dict[str, Any]:
    digest = hashlib.sha256()
    primary = list(table.primary_key.columns)
    statement = select(table).order_by(*primary) if primary else select(table)
    count = 0
    minimum = maximum = None
    for row in connection.execute(statement).mappings():
        encoded = json.dumps(
            {key: _json_value(value) for key, value in row.items()},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        count += 1
        if len(primary) == 1:
            key = row[primary[0].name]
            minimum = key if minimum is None else min(minimum, key)
            maximum = key if maximum is None else max(maximum, key)
    return {"count": count, "primary_key_min": minimum, "primary_key_max": maximum, "sha256": digest.hexdigest()}


def _reconcile(source_engine: Engine, target_engine: Engine) -> dict[str, Any]:
    source_meta, target_meta = MetaData(), MetaData()
    source_meta.reflect(bind=source_engine)
    target_meta.reflect(bind=target_engine)
    tables: dict[str, Any] = {}
    foreign_key_violations: list[dict[str, str]] = []
    with source_engine.connect() as source, target_engine.connect() as target:
        for name in sorted(set(source_meta.tables) - {ALEMBIC_TABLE}):
            source_result = _table_fingerprint(source, source_meta.tables[name])
            target_result = _table_fingerprint(target, target_meta.tables[name])
            tables[name] = {
                "source": source_result,
                "target": target_result,
                "matches": source_result == target_result,
            }
        inspector = inspect(target)
        for table_name in sorted(set(target_meta.tables) - {ALEMBIC_TABLE}):
            for fk in inspector.get_foreign_keys(table_name):
                child_columns = fk.get("constrained_columns") or []
                parent_columns = fk.get("referred_columns") or []
                parent_table = fk.get("referred_table")
                if len(child_columns) != 1 or len(parent_columns) != 1 or not parent_table:
                    continue
                child, parent = target_meta.tables[table_name], target_meta.tables[parent_table]
                parent_join = parent.alias(f"fk_parent_{table_name}_{child_columns[0]}") if child is parent else parent
                orphan_count = target.scalar(
                    select(func.count()).select_from(
                        child.outerjoin(parent_join, child.c[child_columns[0]] == parent_join.c[parent_columns[0]])
                    ).where(child.c[child_columns[0]].is_not(None), parent_join.c[parent_columns[0]].is_(None))
                )
                if orphan_count:
                    foreign_key_violations.append({"table": table_name, "constraint": fk.get("name") or "unnamed"})
    return {
        "tables": tables,
        "foreign_key_violations": foreign_key_violations,
        "all_tables_match": all(item["matches"] for item in tables.values()),
    }


def _write_report(report_dir: Path, payload: dict[str, Any]) -> None:
    machine = report_dir / "migration-report.json"
    human = report_dir / "migration-summary.md"
    machine.write_text(json.dumps(payload, indent=2, sort_keys=True, default=_json_value) + "\n", encoding="utf-8")
    mismatches = [name for name, value in payload["reconciliation"]["tables"].items() if not value["matches"]]
    human.write_text(
        "# PostgreSQL migration rehearsal\n\n"
        f"- Run: `{payload['run_id']}`\n"
        f"- Source revision before copied upgrade: `{payload['source_revision_before']}`\n"
        f"- Accepted target revision: `{payload['target_revision']}`\n"
        f"- Tables transferred: {len(payload['transfer_counts'])}\n"
        f"- Reconciliation: {'PASS' if not mismatches and not payload['reconciliation']['foreign_key_violations'] else 'FAIL'}\n"
        f"- Mismatched tables: {', '.join(mismatches) if mismatches else 'none'}\n"
        f"- Foreign-key violations: {len(payload['reconciliation']['foreign_key_violations'])}\n",
        encoding="utf-8",
    )
    machine.chmod(0o600)
    human.chmod(0o600)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-snapshot", type=Path, required=True)
    parser.add_argument("--target-url", required=True)
    parser.add_argument("--report-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("preflight", "migrate"), default="preflight")
    parser.add_argument("--upgrade-source-copy", action="store_true")
    args = parser.parse_args()

    source = _safe_source(args.source_snapshot)
    original_source = source
    target_url = _safe_target_url(args.target_url)
    report_dir = args.report_dir.expanduser().resolve()
    report_dir.mkdir(parents=True, exist_ok=False)
    report_dir.chmod(0o700)
    head = _head_revision()
    source_revision = _sqlite_revision(source)
    if source_revision != head:
        if not args.upgrade_source_copy:
            raise SystemExit(
                f"Source revision {source_revision!r} is not head {head!r}; rerun with --upgrade-source-copy"
            )
        source, source_revision = _upgrade_snapshot(source, report_dir, head)

    target_engine = create_engine(target_url, pool_pre_ping=True, hide_parameters=True)
    source_engine = create_engine(f"sqlite:///{source}", hide_parameters=True)
    with target_engine.connect() as target:
        if _target_revision(target) != head:
            raise SystemExit("Target schema revision does not match the accepted Alembic head")
        target_meta = MetaData()
        target_meta.reflect(bind=target)
        _assert_empty_target(target, target_meta)
    if args.mode == "preflight":
        print(json.dumps({
            "mode": "preflight", "source_revision": _sqlite_revision(source), "target_revision": head,
            "target": target_url.render_as_string(hide_password=True), "ready": True,
        }, indent=2))
        return

    run_id = f"phase3d4-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:8]}"
    counts = _transfer(source_engine, target_engine, head)
    reconciliation = _reconcile(source_engine, target_engine)
    payload = {
        "run_id": run_id,
        "created_at": datetime.now(UTC).isoformat(),
        "source_snapshot_sha256": hashlib.sha256(original_source.read_bytes()).hexdigest(),
        "migrated_source_copy_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_revision_before": source_revision,
        "source_revision_migrated": _sqlite_revision(source),
        "transformations": [
            "copied source upgraded through the accepted Alembic graph" if source != original_source else "source already at accepted head",
            "naive historical timestamps preserved as UTC without local-time reinterpretation",
            "nullable users.student_id links restored after the users/students foreign-key cycle load",
            "PostgreSQL integer sequences synchronized beyond imported primary keys",
        ],
        "target_revision": head,
        "target": target_url.render_as_string(hide_password=True),
        "transfer_counts": counts,
        "reconciliation": reconciliation,
    }
    _write_report(report_dir, payload)
    if not reconciliation["all_tables_match"] or reconciliation["foreign_key_violations"]:
        raise SystemExit("Migration reconciliation failed")
    print(json.dumps({"run_id": run_id, "status": "passed", "report_dir": str(report_dir)}, indent=2))


if __name__ == "__main__":
    main()

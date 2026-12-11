#!/usr/bin/env python3
"""Create, restore, and verify a logical backup between disposable PostgreSQL databases."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import MetaData, create_engine, func, select, text
from sqlalchemy.engine import URL

from scripts.postgres_migrate import ALEMBIC_TABLE, _reconcile, _safe_target_url


def _command_connection(url: URL) -> tuple[str, dict[str, str]]:
    environment = os.environ.copy()
    if url.password:
        environment["PGPASSWORD"] = url.password
    return url.set(password=None).render_as_string(hide_password=False), environment


def _revision_and_counts(url: URL) -> tuple[str | None, dict[str, int]]:
    engine = create_engine(url, pool_pre_ping=True)
    metadata = MetaData()
    metadata.reflect(bind=engine)
    with engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version")) if ALEMBIC_TABLE in metadata.tables else None
        counts = {
            table.name: int(connection.scalar(select(func.count()).select_from(table)) or 0)
            for table in metadata.sorted_tables if table.name != ALEMBIC_TABLE
        }
    engine.dispose()
    return revision, counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--restore-url", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--docker-container", help="Run pg_dump/pg_restore inside this local PostgreSQL container")
    args = parser.parse_args()

    source_url = _safe_target_url(args.source_url)
    restore_url = _safe_target_url(args.restore_url)
    if source_url.database == restore_url.database:
        raise SystemExit("Restore database must differ from the source database")
    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    output_dir.chmod(0o700)
    backup = output_dir / "phase3d4-postgresql.dump"

    source_revision, source_counts = _revision_and_counts(source_url)
    restore_revision, restore_counts_before = _revision_and_counts(restore_url)
    if restore_revision is not None or any(restore_counts_before.values()):
        raise SystemExit("Restore target must be a separate empty PostgreSQL database")

    started = time.perf_counter()
    if args.docker_container:
        with backup.open("wb") as handle:
            subprocess.run([
                "docker", "exec", args.docker_container, "pg_dump",
                "--format=custom", "--no-owner", "--no-acl",
                "--username", source_url.username or "postgres", "--dbname", source_url.database or "",
            ], check=True, stdout=handle)
    else:
        source_dsn, dump_environment = _command_connection(source_url)
        subprocess.run([
            "pg_dump", "--format=custom", "--no-owner", "--no-acl",
            "--file", str(backup), "--dbname", source_dsn,
        ], check=True, env=dump_environment)
    backup_seconds = time.perf_counter() - started
    backup.chmod(0o600)

    started = time.perf_counter()
    if args.docker_container:
        with backup.open("rb") as handle:
            subprocess.run([
                "docker", "exec", "-i", args.docker_container, "pg_restore",
                "--exit-on-error", "--no-owner", "--no-acl",
                "--username", restore_url.username or "postgres", "--dbname", restore_url.database or "",
            ], check=True, stdin=handle)
    else:
        restore_dsn, restore_environment = _command_connection(restore_url)
        subprocess.run([
            "pg_restore", "--exit-on-error", "--no-owner", "--no-acl",
            "--dbname", restore_dsn, str(backup),
        ], check=True, env=restore_environment)
    restore_seconds = time.perf_counter() - started

    restored_revision, restored_counts = _revision_and_counts(restore_url)
    source_engine, restore_engine = create_engine(source_url), create_engine(restore_url)
    reconciliation = _reconcile(source_engine, restore_engine)
    source_engine.dispose()
    restore_engine.dispose()
    payload = {
        "created_at": datetime.now(UTC).isoformat(),
        "backup_sha256": hashlib.sha256(backup.read_bytes()).hexdigest(),
        "backup_size_bytes": backup.stat().st_size,
        "backup_seconds": round(backup_seconds, 3),
        "restore_seconds": round(restore_seconds, 3),
        "source_revision": source_revision,
        "restored_revision": restored_revision,
        "source_counts": source_counts,
        "restored_counts": restored_counts,
        "reconciliation": reconciliation,
    }
    report = output_dir / "backup-restore-report.json"
    report.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report.chmod(0o600)
    if source_revision != restored_revision or source_counts != restored_counts:
        raise SystemExit("Backup restore counts or Alembic revision do not match")
    if not reconciliation["all_tables_match"] or reconciliation["foreign_key_violations"]:
        raise SystemExit("Backup restore reconciliation failed")
    print(json.dumps({"status": "passed", "report": str(report)}, indent=2))


if __name__ == "__main__":
    main()

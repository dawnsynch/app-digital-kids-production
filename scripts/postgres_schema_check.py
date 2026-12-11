#!/usr/bin/env python3
"""Compare a disposable PostgreSQL schema at Alembic head with ORM metadata."""

from __future__ import annotations

import argparse
import json

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from backend.app import models  # noqa: F401
from backend.app.database import Base
from scripts.postgres_migrate import _head_revision, _safe_target_url


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-url", required=True)
    args = parser.parse_args()
    url = _safe_target_url(args.target_url)
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))
        differences = compare_metadata(
            MigrationContext.configure(connection, opts={"compare_type": True}),
            Base.metadata,
        )
        payload = {
            "alembic_revision": revision,
            "expected_revision": _head_revision(),
            "tables": sorted(inspect(connection).get_table_names()),
            "metadata_differences": [str(item) for item in differences],
        }
    engine.dispose()
    print(json.dumps(payload, indent=2, sort_keys=True))
    if payload["alembic_revision"] != payload["expected_revision"] or differences:
        raise SystemExit("PostgreSQL schema does not match the accepted ORM metadata")


if __name__ == "__main__":
    main()

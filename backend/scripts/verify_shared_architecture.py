from sqlalchemy import text

from app.config import Settings
from app.db.models import Base
from app.db.session import make_engine


engine = make_engine(Settings())
problems = []

expected_tables = set(Base.metadata.tables.keys())
expected_tables.add("alembic_version")

assert engine.dialect.name == "postgresql"

with engine.connect() as conn:

    # 1. PostgreSQL connectivity
    database = conn.execute(
        text("SELECT current_database()")
    ).scalar()

    print("Database:", database)

    # 2. Check pgvector
    vector = conn.execute(text("""
        SELECT e.extversion, n.nspname
        FROM pg_extension e
        JOIN pg_namespace n ON n.oid = e.extnamespace
        WHERE e.extname = 'vector'
    """)).fetchone()

    if vector:
        print("pgvector version:", vector[0])
        print("pgvector schema:", vector[1])

        schema = conn.dialect.identifier_preparer.quote(vector[1])

        distance = conn.execute(text(f"""
            SELECT
                CAST('[1,0,0]' AS {schema}.vector)
                OPERATOR({schema}.<=>)
                CAST('[1,0,0]' AS {schema}.vector)
        """)).scalar()

        print("Vector distance test:", distance)

        if abs(float(distance)) > 0.000001:
            problems.append("Unexpected vector distance")
    else:
        problems.append("pgvector is not installed")

    # 3. Check public tables and RLS
    rows = conn.execute(text("""
        SELECT tablename, rowsecurity
        FROM pg_tables
        WHERE schemaname = 'public'
        ORDER BY tablename
    """)).fetchall()

    actual_tables = {row[0]: row[1] for row in rows}

    print("\n=== SHARED TABLES AND RLS ===")

    for name in sorted(expected_tables):

        if name not in actual_tables:
            problems.append(f"Missing table: {name}")
            print(f"{name}: MISSING")
            continue

        enabled = actual_tables[name]

        print(f"{name}: RLS={enabled}")

        if not enabled:
            problems.append(f"RLS disabled: {name}")

    # 4. Verify expected columns
    columns = conn.execute(text("""
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
    """)).fetchall()

    actual_columns = {}

    for table_name, column_name in columns:
        actual_columns.setdefault(
            table_name, set()
        ).add(column_name)

    print("\n=== SCHEMA VERIFICATION ===")

    for name, table in Base.metadata.tables.items():

        expected_columns = set(table.columns.keys())

        missing = expected_columns - actual_columns.get(
            name, set()
        )

        if missing:
            problems.append(
                f"{name}: missing columns {sorted(missing)}"
            )
        else:
            print(f"{name}: OK")

engine.dispose()

if problems:

    print("\n=== PROBLEMS ===")

    for problem in problems:
        print("-", problem)

    raise SystemExit(1)

print("\nPASS: Shared database architecture verified.")
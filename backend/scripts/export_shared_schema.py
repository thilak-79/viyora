import json
from pathlib import Path

from app.db.models import Base


result = {}

for name, table in Base.metadata.tables.items():

    result[name] = {
        "columns": [
            {
                "name": column.name,
                "type": str(column.type),
                "nullable": column.nullable,
                "primary_key": column.primary_key
            }
            for column in table.columns
        ],

        "foreign_keys": [
            {
                "column": fk.parent.name,
                "references": fk.target_fullname
            }
            for fk in table.foreign_keys
        ],

        "constraints": [
            {
                "name": constraint.name,
                "type": type(constraint).__name__,
                "columns": list(constraint.columns.keys())
            }
            for constraint in table.constraints
        ],

        "indexes": [
            {
                "name": index.name,
                "columns": list(index.columns.keys()),
                "unique": index.unique
            }
            for index in table.indexes
        ]
    }

output = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "shared_schema.json"
)

output.write_text(
    json.dumps(result, indent=2, sort_keys=True),
    encoding="utf-8"
)

print("Schema exported successfully:", output)
print("Application tables documented:", len(result))
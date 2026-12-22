import json
from pathlib import Path
from app.main import app
path=Path(__file__).resolve().parents[2]/"docs"/"openapi.json"
path.write_text(json.dumps(app.openapi(),indent=2), encoding="utf-8")
print(path)

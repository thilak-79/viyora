"""Hosted demo entrypoint: one instance, one worker, no automatic migrations."""
import os
import uvicorn
from scripts.check_deployment import main as preflight

if __name__ == "__main__":
    if preflight():
        raise SystemExit(1)
    try:
        port = int(os.getenv("PORT", "8000"))
        if not 1 <= port <= 65535:
            raise ValueError()
    except ValueError:
        raise SystemExit("Invalid PORT") from None
    uvicorn.run("app.main:app", host="0.0.0.0", port=port,
                workers=1, access_log=False)

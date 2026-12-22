from typing import Annotated
from uuid import UUID
from fastapi import Header, HTTPException, Request
from app.db.repository import hash_value

def owner_hash(x_viyora_session: Annotated[str, Header(alias="X-Viyora-Session")]):
    # Local prototype capability token. Frontend generates UUIDv4 and keeps private.
    try:
        token=UUID(x_viyora_session)
        if token.version != 4:
            raise ValueError()
    except (ValueError, AttributeError):
        raise HTTPException(401, detail="Use a random UUIDv4 X-Viyora-Session token")
    return hash_value(str(token))

def db_session(request: Request):
    with request.app.state.session_factory() as db:
        yield db

def missing():
    raise HTTPException(404, detail="Resource not found")

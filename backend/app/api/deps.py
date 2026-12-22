from typing import Annotated
from uuid import UUID
from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from app.db.repository import hash_value
from app.security import verified_supabase_user

bearer = HTTPBearer(auto_error=False)


def owner_hash(
    request: Request,
    x_viyora_session: Annotated[str | None, Header(alias="X-Viyora-Session")] = None,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None,
):
    settings = request.app.state.settings

    if settings.auth_mode == "supabase":
        if not credentials or credentials.scheme.lower() != "bearer":
            raise HTTPException(401, "Bearer access token required")
        user_id = verified_supabase_user(settings, credentials.credentials)
        # Isolate identities by provider and project. Legacy demo data is separate.
        owner = hash_value(f"supabase:{settings.supabase_url.rstrip('/')}:{user_id}")
    else:
        try:
            token = UUID(x_viyora_session or "")
            if token.version != 4:
                raise ValueError()
        except (ValueError, AttributeError):
            raise HTTPException(401, detail="Use a random UUIDv4 X-Viyora-Session token") from None
        owner = hash_value(str(token))

    if request.method == "POST" and request.url.path == "/api/v1/assessments":
        request.app.state.assessment_limiter.check(owner)
    return owner

def db_session(request: Request):
    with request.app.state.session_factory() as db:
        yield db

def missing():
    raise HTTPException(404, detail="Resource not found")

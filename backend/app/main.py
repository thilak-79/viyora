from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, update
from app.config import Settings
from app.api.routes import router
from app.db.session import make_engine, make_session_factory
from app.db.models import RunRow, utcnow
from app.agents.graph import build_graph
from app.integrations.demo import DemoServices
from app.integrations.live import LiveServices

def create_app(settings:Settings|None=None, services=None):
    settings=settings or Settings()
    engine=make_engine(settings)
    factory=make_session_factory(engine)
    services=services if services is not None else (DemoServices() if settings.data_mode=="demo" else LiveServices())
    graph=build_graph(settings,services)

    @asynccontextmanager
    async def lifespan(app):
        # This MVP intentionally uses a single worker and in-process background tasks.
        # Interrupted work is marked failed on service start, Never run this recovery
        # simultaneously with a second worker. Durable queue required for production.
        try:
            if "assessment_runs" in inspect(engine).get_table_names():
                with factory() as db:
                    db.execute(update(RunRow).where(RunRow.state.in_(["queued","running"])).values(
                        state="failed",updated_at=utcnow(),result={"warnings":["Previous run interrupted by backend restart. Create a new assessment."]}))
                    db.commit()
        except Exception:
            # /health will return 503; no schema created implicitly.
            pass
        yield
        engine.dispose()

    app=FastAPI(title="Viyora API",version="0.1.0",lifespan=lifespan,
        description="Agentic workflow and typed contracts. DEMO mode uses synthetic examples only.")
    app.state.settings=settings
    app.state.engine=engine
    app.state.session_factory=factory
    app.state.graph=graph
    app.add_middleware(CORSMiddleware,allow_origins=settings.origins,allow_methods=["GET","POST","PATCH","OPTIONS"],
        allow_headers=["Content-Type","X-Viyora-Session","Idempotency-Key"])
    app.include_router(router)
    return app

app=create_app()

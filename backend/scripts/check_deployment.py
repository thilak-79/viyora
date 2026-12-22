"""Check settings and shared schema without mutating the database."""
from app.config import Settings
from app.db.session import make_engine
from app.deployment import verify_deployment

def main():
    engine = None
    try:
        settings = Settings()
        if settings.app_env != "deployment":
            raise RuntimeError("Set APP_ENV=deployment for the preflight")
        if settings.data_mode != "demo":
            raise RuntimeError("Live adapters have not been validated for this demo deployment")
        engine = make_engine(settings)
        verify_deployment(engine)
        print("PASS: Deployment settings, PostgreSQL schema, migration heads, RLS and pgvector.")
        return 0
    except Exception as exc:
        # Do not reveal DSNs, credentials or raw errors.
        print(f"FAIL: Deployment preflight ({type(exc).__name__}). Check README and settings.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()

if __name__ == "__main__":
    raise SystemExit(main())

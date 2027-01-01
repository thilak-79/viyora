"""Check settings and shared schema without mutating the database."""
from app.config import Settings
from app.db.session import make_engine
from app.deployment import HostedDemoError, verify_deployment, verify_hosted_demo

def main():
    engine = None
    try:
        settings = Settings()
        if settings.app_env != "deployment":
            raise RuntimeError("Set APP_ENV=deployment for the preflight")
        verify_hosted_demo(settings)
        engine = make_engine(settings)
        verify_deployment(engine)
        print("PASS: Demo mode, data files, deployment settings, PostgreSQL schema, migration heads, RLS and pgvector.")
        return 0
    except HostedDemoError as exc:
        print(f"FAIL: Deployment preflight. {exc}.")
        return 1
    except Exception as exc:
        # Do not reveal DSNs, credentials or raw errors.
        print(f"FAIL: Deployment preflight ({type(exc).__name__}). Check README and settings.")
        return 1
    finally:
        if engine is not None:
            engine.dispose()

if __name__ == "__main__":
    raise SystemExit(main())

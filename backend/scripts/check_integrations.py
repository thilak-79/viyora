from importlib import import_module
from inspect import signature

services = [
    ("RAG", "app.rag.service", "discover", 2),
    ("Eligibility", "app.eligibility.service", "evaluate", 2),
    ("Financial", "app.financial_engine.service", "calculate", 1),
    ("Business Intelligence", "app.business_intel.service", "enrich", 1)
]

ready = 0

for name, module_path, function_name, arguments in services:

    try:
        module = import_module(module_path)
        function = getattr(module, function_name)

        if not callable(function):
            raise TypeError("Service is not callable")

        signature(function).bind(*([None] * arguments))

        print(f"[READY] {name}")
        ready += 1

    except Exception as exc:
        print(f"[NOT READY] {name}: {type(exc).__name__}")

print(f"\nAvailable services: {ready}/{len(services)}")

if ready != len(services):
    print("Keep DATA_MODE=demo.")
    raise SystemExit(1)
else:
    print("All service interfaces are available.")
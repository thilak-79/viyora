import httpx

from app.config import Settings

settings = Settings()

print("LLM Enabled:", settings.llm_enabled)
print("Model:", settings.llm_model)

response = httpx.post(
    settings.llm_base_url.rstrip("/") + "/chat/completions",
    headers={
        "Authorization": (
            f"Bearer {settings.llm_api_key.get_secret_value()}"
        )
    },
    json={
        "model": settings.llm_model,
        "messages": [
            {
                "role": "user",
                "content": "Reply with: Gemini connected to Viyora successfully."
            }
        ],
        "max_tokens": 1024
    },
    timeout=30
)

print("HTTP Status:", response.status_code)

if response.is_success:
    result = response.json()
    print(result["choices"][0]["message"]["content"])
else:
    print(response.json().get("error", {}).get("message"))
    raise SystemExit(1)
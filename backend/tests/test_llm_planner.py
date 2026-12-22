import json
from unittest.mock import patch
from uuid import uuid4

import httpx

from app.config import Settings
from app.schemas.models import BusinessProfile
from app.agents.planner import plan_discovery


def sample_profile():
    return BusinessProfile(
        profile_id=uuid4(),
        sector="bakery",
        idea="Start a bakery",
        business_stage="idea"
    )


def mock_settings():
    return Settings(
        llm_base_url=(
            "https://generativelanguage.googleapis.com/v1beta/openai"
        ),
        llm_api_key="test-key",
        llm_model="gemini-test"
    )


def mock_response(content, status=200):

    return httpx.Response(
        status_code=status,
        request=httpx.Request(
            "POST",
            "https://generativelanguage.googleapis.com/"
            "v1beta/openai/chat/completions"
        ),
        json={
            "choices": [
                {
                    "message": {
                        "content": content
                    }
                }
            ]
        }
    )


def test_llm_success():

    content = json.dumps({
        "loan_query": "Bakery SME financing Sri Lanka",
        "tender_query": "Bakery tenders Sri Lanka"
    })

    with patch(
        "app.agents.planner.httpx.post",
        return_value=mock_response(content)
    ) as mock_call:

        plan, planner, warnings = plan_discovery(
            sample_profile(),
            mock_settings()
        )

        assert planner == "llm:gemini-test"
        assert plan.loan_query == "Bakery SME financing Sri Lanka"
        assert warnings == []

        body = mock_call.call_args.kwargs["json"]
        assert body["response_format"]["type"] == "json_schema"


def test_llm_timeout_fallback():

    with patch(
        "app.agents.planner.httpx.post",
        side_effect=httpx.ReadTimeout("Simulated timeout")
    ):

        plan, planner, warnings = plan_discovery(
            sample_profile(),
            mock_settings()
        )

        assert planner == "deterministic-v1"
        assert warnings


def test_invalid_json_fallback():

    with patch(
        "app.agents.planner.httpx.post",
        return_value=mock_response("Invalid JSON")
    ):

        plan, planner, warnings = plan_discovery(
            sample_profile(),
            mock_settings()
        )

        assert planner == "deterministic-v1"
        assert warnings


def test_rate_limit_fallback():

    with patch(
        "app.agents.planner.httpx.post",
        return_value=mock_response("", status=429)
    ):

        plan, planner, warnings = plan_discovery(
            sample_profile(),
            mock_settings()
        )

        assert planner == "deterministic-v1"
        assert warnings


def test_llm_disabled():

    settings = Settings(
        llm_base_url="",
        llm_api_key="",
        llm_model=""
    )

    with patch("app.agents.planner.httpx.post") as call:

        plan, planner, warnings = plan_discovery(
            sample_profile(),
            settings
        )

        assert planner == "deterministic-v1"
        assert warnings == []

        call.assert_not_called()
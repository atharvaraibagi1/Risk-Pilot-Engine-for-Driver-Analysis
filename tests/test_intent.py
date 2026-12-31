from types import SimpleNamespace
from unittest.mock import MagicMock

from backend.app import investigation
from backend.app.reporting_scope import question_dates


def test_optional_model_can_select_only_a_supported_metric(monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("RISK_PILOT_OPENAI_MODEL", "test-model")
    client = MagicMock()
    parser = client.return_value.__enter__.return_value.responses.parse
    parser.return_value = SimpleNamespace(output_parsed=investigation.ModelIntent(metric="expected_shortfall"))
    monkeypatch.setattr(investigation, "OpenAI", client)

    request = investigation.Request(question="Tell me about the tail on 2026-01-12", book_id=730001)
    resolved = investigation.resolve({"request": request})

    assert resolved["metric"] == "expected_shortfall"
    assert resolved["request"].book_id == 730001
    assert question_dates(resolved["request"].question, 2025)[0].isoformat() == "2026-01-12"
    assert parser.call_args.kwargs["store"] is False


def test_local_intent_distinguishes_official_and_stress_pnl(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    for question, expected in (
        ("Why did P&L deteriorate after the yield shock?", "pnl"),
        ("Show a parallel stress P&L comparison", "stress"),
        ("Show the effect of a yield shock", "stress"),
    ):
        assert investigation.resolve({"request": investigation.Request(question=question)})["metric"] == expected

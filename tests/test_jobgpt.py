import sys
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from swelist.main import app

runner = CliRunner()

MOCK_REPLY = "Mocked AI response."


def test_why_company_basic():
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY):
        result = runner.invoke(app, ["jobgpt", "why-company", "Stripe"])
    assert result.exit_code == 0, result.output
    assert MOCK_REPLY in result.output


def test_why_company_with_background():
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY) as mock_call:
        result = runner.invoke(app, ["jobgpt", "why-company", "Stripe", "--background", "5yr data eng"])
    assert result.exit_code == 0, result.output
    _, user, _ = mock_call.call_args.args
    assert "5yr data eng" in user


def test_behavioral_basic():
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY):
        result = runner.invoke(app, ["jobgpt", "behavioral", "Tell me about a conflict"])
    assert result.exit_code == 0, result.output
    assert MOCK_REPLY in result.output


def test_behavioral_with_resume(tmp_path):
    resume = tmp_path / "resume.txt"
    resume.write_text("Senior engineer at AWS for 5 years.")
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY) as mock_call:
        result = runner.invoke(
            app,
            ["jobgpt", "behavioral", "Tell me about a time you led a project", "--resume", str(resume)],
        )
    assert result.exit_code == 0, result.output
    _, user, _ = mock_call.call_args.args
    assert "Senior engineer at AWS" in user


def test_behavioral_missing_resume():
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY):
        result = runner.invoke(app, ["jobgpt", "behavioral", "Question", "--resume", "/nonexistent/resume.txt"])
    assert result.exit_code != 0


def test_ask_basic():
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY):
        result = runner.invoke(app, ["jobgpt", "ask", "What salary should I negotiate?"])
    assert result.exit_code == 0, result.output
    assert MOCK_REPLY in result.output


def test_missing_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with patch.dict(sys.modules, {"openai": MagicMock()}):
        result = runner.invoke(app, ["jobgpt", "ask", "Question"])
    assert result.exit_code == 1
    assert "OPENAI_API_KEY" in result.output


def test_missing_openai_package(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    with patch.dict(sys.modules, {"openai": None}):
        result = runner.invoke(app, ["jobgpt", "ask", "Question"])
    assert result.exit_code == 1
    assert "swelist[ai]" in result.output


def test_system_prompt_used():
    with patch("swelist.jobgpt._call_openai", return_value=MOCK_REPLY) as mock_call:
        runner.invoke(app, ["jobgpt", "why-company", "Google"])
    system, _, _ = mock_call.call_args.args
    assert "career coach" in system.lower()


@pytest.fixture
def completion(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    sdk = MagicMock()
    sdk.OpenAIError = RuntimeError
    monkeypatch.setitem(sys.modules, "openai", sdk)
    create = sdk.OpenAI.return_value.__enter__.return_value.chat.completions.create
    create.return_value.choices = [MagicMock(message=MagicMock(content=f"  {MOCK_REPLY}  "))]
    return create


def test_resume_excerpt_counts_characters(tmp_path, completion):
    resume = tmp_path / "resume.txt"
    excerpt = "é" * 2000
    resume.write_text(excerpt + "private tail", encoding="utf-8")
    result = runner.invoke(app, ["jobgpt", "behavioral", "Example?", "--resume", str(resume)])
    assert result.exit_code == 0, result.output
    prompt = completion.call_args.kwargs["messages"][1]["content"]
    assert excerpt in prompt
    assert "private tail" not in prompt


def test_invalid_resume_stops_before_request(tmp_path, completion):
    resume = tmp_path / "invalid.txt"
    resume.write_bytes(b"\xff")
    result = runner.invoke(app, ["jobgpt", "behavioral", "Example?", "--resume", str(resume)])
    assert result.exit_code == 1
    assert "UTF-8" in result.output
    completion.assert_not_called()


def test_api_failure_hides_sensitive_details(completion):
    completion.side_effect = RuntimeError("private response details")
    result = runner.invoke(app, ["jobgpt", "ask", "Question"])
    assert result.exit_code == 1
    assert "OpenAI request failed" in result.output
    assert "private response details" not in result.output


@pytest.mark.parametrize(
    "choices", [[], [MagicMock(message=MagicMock(content=None))], [MagicMock(message=MagicMock(content=" "))]]
)
def test_empty_response(choices, completion):
    completion.return_value.choices = choices
    result = runner.invoke(app, ["jobgpt", "ask", "Question"])
    assert result.exit_code == 1
    assert "no answer" in result.output


@pytest.fixture
def clipboard(monkeypatch):
    module = MagicMock()
    module.PyperclipException = RuntimeError
    monkeypatch.setitem(sys.modules, "pyperclip", module)
    return module.copy


def test_ask_honors_model_and_leaves_clipboard_alone(completion, clipboard):
    result = runner.invoke(app, ["jobgpt", "ask", "Question", "--model", "my-model"])
    assert result.exit_code == 0, result.output
    assert completion.call_args.kwargs["model"] == "my-model"
    assert completion.call_args.kwargs["messages"][1] == {"role": "user", "content": "Question"}
    clipboard.assert_not_called()


@pytest.mark.usefixtures("completion")
def test_copy_uses_plain_answer(clipboard):
    result = runner.invoke(app, ["jobgpt", "ask", "Question", "--copy"])
    assert result.exit_code == 0, result.output
    clipboard.assert_called_once_with(MOCK_REPLY)
    assert "Copied to clipboard" in result.output


@pytest.mark.usefixtures("completion")
@pytest.mark.parametrize("error", [RuntimeError(), OSError()])
def test_clipboard_failure_keeps_answer(clipboard, error):
    clipboard.side_effect = error
    result = runner.invoke(app, ["jobgpt", "ask", "Question", "--copy"])
    assert result.exit_code == 0, result.output
    assert MOCK_REPLY in result.output
    assert "Could not copy" in result.output


@pytest.mark.usefixtures("completion")
def test_missing_clipboard_package_keeps_answer(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyperclip", None)
    result = runner.invoke(app, ["jobgpt", "ask", "Question", "--copy"])
    assert result.exit_code == 0, result.output
    assert MOCK_REPLY in result.output
    assert "swelist[ai]" in result.output

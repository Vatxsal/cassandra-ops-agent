"""Unit tests for VertexLLM (fake client, no network)."""

from __future__ import annotations

import pytest
from google.genai import errors as genai_errors
from google.genai import types

from opsagent.agent import llm as llm_module
from opsagent.agent.llm import (
    LLMError,
    Message,
    ToolCall,
    ToolSpec,
    VertexLLM,
    to_contents,
)
from opsagent.config import Settings

ECHO_TOOL = ToolSpec(
    name="echo",
    description="Echo text back.",
    parameters={
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
        "additionalProperties": False,
    },
)


def _settings(**overrides) -> Settings:
    values = {
        "gemini_model": "test-model",
        "google_cloud_project": "test-project",
        "google_cloud_location": "global",
        "llm_timeout_seconds": 60,
        "llm_max_retries": 3,
        "llm_mode": "vertex",
    }
    values.update(overrides)
    return Settings(**values)


def _install_settings(monkeypatch, **overrides) -> Settings:
    settings = _settings(**overrides)
    monkeypatch.setattr(llm_module, "get_settings", lambda: settings)
    return settings


class FakeModels:
    def __init__(self, results: list[object]) -> None:
        self.results = results
        self.calls = 0
        self.last_kwargs: dict | None = None

    def generate_content(self, *, model: str, contents, config):
        self.last_kwargs = {"model": model, "contents": contents, "config": config}
        index = min(self.calls, len(self.results) - 1)
        self.calls += 1
        result = self.results[index]
        if isinstance(result, BaseException):
            raise result
        return result


class FakeClient:
    def __init__(self, results: list[object]) -> None:
        self.models = FakeModels(results)


def _response(*parts: types.Part, prompt: int = 3, output: int = 5):
    content = types.Content(role="model", parts=list(parts))
    candidate = types.Candidate(content=content)
    usage = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=prompt,
        candidates_token_count=output,
        total_token_count=prompt + output,
    )
    return types.GenerateContentResponse(candidates=[candidate], usage_metadata=usage)


def _text_response(text: str):
    return _response(types.Part(text=text))


def _tool_response(name: str, args: dict):
    return _response(types.Part(function_call=types.FunctionCall(name=name, args=args)))


def test_to_contents_excludes_system_and_maps_roles() -> None:
    messages = [
        Message(role="system", content="system prompt"),
        Message(role="user", content="hello"),
        Message(role="assistant", content="hi there"),
    ]
    contents = to_contents(messages)

    assert [content.role for content in contents] == ["user", "model"]
    assert contents[0].parts[0].text == "hello"
    assert contents[1].parts[0].text == "hi there"


def test_to_contents_merges_consecutive_tool_results_in_order() -> None:
    messages = [
        Message(role="system", content="sys"),
        Message(role="user", content="go"),
        Message(
            role="assistant",
            content="",
            tool_calls=[
                ToolCall(id="call_1", name="first", args={}),
                ToolCall(id="call_2", name="second", args={}),
            ],
        ),
        Message(role="tool", content='{"ok": 1}', tool_call_id="call_1", name="first"),
        Message(role="tool", content='{"ok": 2}', tool_call_id="call_2", name="second"),
    ]
    contents = to_contents(messages)

    assert [content.role for content in contents] == ["user", "model", "user"]
    model_content = contents[1]
    assert [part.function_call.name for part in model_content.parts] == [
        "first",
        "second",
    ]
    merged = contents[2]
    assert len(merged.parts) == 2
    assert [part.function_response.name for part in merged.parts] == ["first", "second"]
    assert merged.parts[0].function_response.response == {"result": {"ok": 1}}
    assert merged.parts[1].function_response.response == {"result": {"ok": 2}}


def test_to_contents_reuses_raw_unchanged() -> None:
    raw = types.Content(role="model", parts=[types.Part(text="original")])
    messages = [
        Message(role="system", content="s"),
        Message(role="user", content="u"),
        Message(role="assistant", content="ignored", raw=raw),
    ]
    contents = to_contents(messages)
    assert contents[-1] is raw


def test_parse_text_only(monkeypatch) -> None:
    _install_settings(monkeypatch)
    fake = FakeClient([_text_response("hello")])
    llm = VertexLLM(client=fake, model="test-model")

    response = llm.generate([Message(role="user", content="hi")], [])

    assert response.text == "hello"
    assert response.tool_calls == []
    assert response.raw is fake.models.results[0].candidates[0].content
    assert llm.last_usage == {"input": 3, "output": 5}


def test_parse_tool_calls_only(monkeypatch) -> None:
    _install_settings(monkeypatch)
    response_obj = _response(
        types.Part(function_call=types.FunctionCall(name="echo", args={"text": "a"})),
        types.Part(function_call=types.FunctionCall(name="echo", args={"text": "b"})),
    )
    fake = FakeClient([response_obj])
    llm = VertexLLM(client=fake, model="test-model")

    response = llm.generate([Message(role="user", content="hi")], [ECHO_TOOL])

    assert response.text is None
    assert [(call.id, call.name, call.args) for call in response.tool_calls] == [
        ("call_1", "echo", {"text": "a"}),
        ("call_2", "echo", {"text": "b"}),
    ]


def test_parse_mixed_and_ignore_thought_text(monkeypatch) -> None:
    _install_settings(monkeypatch)
    response_obj = _response(
        types.Part(text="thought", thought=True),
        types.Part(text="first"),
        types.Part(function_call=types.FunctionCall(name="echo", args={"text": "x"})),
        types.Part(text="second"),
    )
    fake = FakeClient([response_obj])
    llm = VertexLLM(client=fake, model="test-model")

    response = llm.generate([Message(role="user", content="hi")], [ECHO_TOOL])

    assert response.text == "first\nsecond"
    assert [call.name for call in response.tool_calls] == ["echo"]


def test_generate_builds_config(monkeypatch) -> None:
    _install_settings(monkeypatch)
    fake = FakeClient([_text_response("ok")])
    llm = VertexLLM(client=fake, model="test-model")

    llm.generate(
        [Message(role="system", content="sys"), Message(role="user", content="hi")], [ECHO_TOOL]
    )

    config = fake.models.last_kwargs["config"]
    assert config.temperature == pytest.approx(0.2)
    assert config.automatic_function_calling.disable is True
    assert config.system_instruction == "sys"
    declarations = config.tools[0].function_declarations
    assert declarations[0].name == "echo"
    assert declarations[0].parameters_json_schema == ECHO_TOOL.parameters


def test_retry_then_success(monkeypatch) -> None:
    _install_settings(monkeypatch, llm_max_retries=3)
    delays: list[float] = []
    monkeypatch.setattr(llm_module.time, "sleep", lambda seconds: delays.append(seconds))

    busy = genai_errors.ServerError(503, {"error": {"message": "busy"}})
    fake = FakeClient([busy, busy, _text_response("recovered")])
    llm = VertexLLM(client=fake, model="test-model")

    response = llm.generate([Message(role="user", content="hi")], [])

    assert response.text == "recovered"
    assert fake.models.calls == 3
    assert delays == [1.0, 2.0]


def test_retry_exhausted_raises_llm_error(monkeypatch) -> None:
    _install_settings(monkeypatch, llm_max_retries=1)
    monkeypatch.setattr(llm_module.time, "sleep", lambda seconds: None)
    busy = genai_errors.ServerError(503, {"error": {"message": "busy"}})
    fake = FakeClient([busy, busy])
    llm = VertexLLM(client=fake, model="test-model")

    with pytest.raises(LLMError):
        llm.generate([Message(role="user", content="hi")], [])
    assert fake.models.calls == 2


def test_non_transient_error_raises_llm_error(monkeypatch) -> None:
    _install_settings(monkeypatch)
    bad_request = genai_errors.ClientError(400, {"error": {"message": "bad request"}})
    fake = FakeClient([bad_request])
    llm = VertexLLM(client=fake, model="test-model")

    with pytest.raises(LLMError):
        llm.generate([Message(role="user", content="hi")], [])
    assert fake.models.calls == 1


def test_empty_response_raises_llm_error(monkeypatch) -> None:
    _install_settings(monkeypatch)
    empty = types.GenerateContentResponse(candidates=[])
    fake = FakeClient([empty])
    llm = VertexLLM(client=fake, model="test-model")

    with pytest.raises(LLMError, match="empty or blocked response"):
        llm.generate([Message(role="user", content="hi")], [])


def test_missing_model_raises_value_error(monkeypatch) -> None:
    _install_settings(monkeypatch, gemini_model="", google_cloud_project="")
    with pytest.raises(ValueError, match="GEMINI_MODEL"):
        VertexLLM(client=FakeClient([_text_response("x")]))


def test_missing_project_raises_value_error_without_client(monkeypatch) -> None:
    _install_settings(monkeypatch, gemini_model="test-model", google_cloud_project="")
    with pytest.raises(ValueError, match="GOOGLE_CLOUD_PROJECT"):
        VertexLLM()

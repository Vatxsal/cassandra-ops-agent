"""LLM interface, message models, MockLLM and the Vertex AI client."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Literal, Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field

from ..config import get_settings

_LOGGER = logging.getLogger("opsagent.agent.llm")


class LLMError(Exception):
    """Raised when the LLM call cannot produce a usable response."""


class ToolCall(BaseModel):
    id: str
    name: str
    args: dict


class ToolSpec(BaseModel):
    name: str
    description: str
    parameters: dict


class Message(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None
    raw: Any | None = Field(default=None, exclude=True)


class LLMResponse(BaseModel):
    text: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    raw: Any | None = Field(default=None, exclude=True)


class LLMClient(Protocol):
    """Anything that can turn a message history into the next LLM step."""

    def generate(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse: ...


class Facts(BaseModel):
    """Everything the mock agent may use, derived only from the message history."""

    incident_id: str = ""
    server_id: str = ""
    incident_type: str = ""
    skill_loaded: bool = False
    metrics_read: bool = False
    diagnosed: bool = False
    diagnosis: str | None = None
    cause: str | None = None
    metrics_result: dict | None = None
    actions_tried: list[str] = Field(default_factory=list)
    last_action_name: str | None = None
    last_action_status: str | None = None
    verification: Literal["none", "passed", "failed", "insufficient"] = "none"
    resolved: bool = False
    escalated: bool = False
    last_policy_rejected: str | None = None


_SKILL_BY_INCIDENT_TYPE = {
    "high_cpu": "high-cpu-triage",
    "disk_full": "disk-full-cleanup",
    "service_down": "service-down-recovery",
    "memory_leak": "memory-leak-diagnosis",
}

_ACTION_LADDERS = {
    ("high_cpu", "traffic_surge"): ["scale_up", "restart_service"],
    ("high_cpu", "runaway_process"): ["kill_runaway_process", "restart_service"],
    ("disk_full", None): ["clear_logs", "expand_disk"],
    ("service_down", None): ["restart_service"],
    ("memory_leak", None): ["restart_service"],
}


def _parse_json(content: str) -> dict:
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _first_user_incident(messages: list[Message]) -> dict:
    for message in messages:
        if message.role == "user":
            return _parse_json(message.content)
    return {}


def _cause_from_text(text: str) -> str | None:
    if "traffic_surge" in text:
        return "traffic_surge"
    if "runaway_process" in text:
        return "runaway_process"
    return None


def _metric_samples(metrics_result: dict) -> list[dict]:
    samples = metrics_result.get("samples")
    return samples if isinstance(samples, list) else []


def _diagnose(incident_type: str, server_id: str, metrics_result: dict) -> tuple[str, float]:
    samples = _metric_samples(metrics_result)
    if not samples:
        return f"No metric data available for {server_id}.", 0.0

    newest = samples[0]
    if incident_type == "high_cpu":
        recent = samples[:3]
        net_values = [float(sample.get("net_in_kbps", 0.0)) for sample in recent]
        avg_net = sum(net_values) / len(net_values)
        cause = "traffic_surge" if avg_net > 2000 else "runaway_process"
        cpu = float(newest.get("cpu_pct", 0.0))
        diagnosis = (
            f"High CPU on {server_id} caused by {cause}: cpu_pct={cpu:.1f}% with "
            f"average net_in_kbps={avg_net:.0f} over the 3 newest samples."
        )
        return diagnosis, 0.9

    if incident_type == "disk_full":
        disk = float(newest.get("disk_pct", 0.0))
        oldest = float(samples[-1].get("disk_pct", 0.0))
        diagnosis = (
            f"Disk full on {server_id}: disk_pct={disk:.1f}% and rising by "
            f"{disk - oldest:.1f} points across {len(samples)} samples."
        )
        return diagnosis, 0.85

    if incident_type == "service_down":
        error_rate = float(newest.get("error_rate", 0.0))
        diagnosis = (
            f"Service down on {server_id}: error_rate={error_rate:.2f} with CPU and "
            "inbound network collapsed."
        )
        return diagnosis, 0.95

    if incident_type == "memory_leak":
        mem = float(newest.get("mem_pct", 0.0))
        oldest = float(samples[-1].get("mem_pct", 0.0))
        diagnosis = (
            f"Memory leak on {server_id}: mem_pct={mem:.1f}% and rising by "
            f"{mem - oldest:.1f} points across {len(samples)} samples."
        )
        return diagnosis, 0.85

    return f"Unknown incident type {incident_type!r} on {server_id}.", 0.2


def _apply_tool_result(facts: Facts, call: ToolCall | None, content: str) -> None:
    name = (call.name if call is not None else "") or ""
    args = call.args if call is not None else {}
    result = _parse_json(content)

    if name == "load_skill":
        facts.skill_loaded = True
    elif name == "get_recent_metrics":
        facts.metrics_read = True
        facts.metrics_result = result
    elif name == "record_diagnosis":
        facts.diagnosed = True
        diagnosis = str(result.get("diagnosis") or args.get("diagnosis") or "")
        if diagnosis:
            facts.diagnosis = diagnosis
            facts.cause = _cause_from_text(diagnosis) or facts.cause
    elif name == "propose_action":
        status = result.get("status")
        action_name = str(args.get("action_name") or "")
        if status == "rejected_by_policy":
            facts.last_policy_rejected = str(result.get("reason") or "rejected by policy")
        else:
            if action_name and action_name not in facts.actions_tried:
                facts.actions_tried.append(action_name)
            facts.last_action_name = action_name or facts.last_action_name
            facts.last_action_status = status or facts.last_action_status
            facts.last_policy_rejected = None
            facts.verification = "none"
    elif name == "check_recovery":
        if result.get("reason") == "insufficient_samples":
            facts.verification = "insufficient"
        elif result.get("recovered") is True:
            facts.verification = "passed"
        elif result.get("recovered") is False:
            facts.verification = "failed"
    elif name == "resolve_incident":
        if "error" not in result and result.get("status") == "resolved":
            facts.resolved = True
    elif (
        name == "escalate_incident"
        and "error" not in result
        and result.get("status") == "escalated"
    ):
        facts.escalated = True


def _apply_resume(facts: Facts, data: dict) -> None:
    for action in data.get("actions", []):
        name = str(action.get("action_name") or "")
        if name and name not in facts.actions_tried:
            facts.actions_tried.append(name)
        if name:
            facts.last_action_name = name
        status = action.get("status")
        if status:
            facts.last_action_status = str(status)

    for event in data.get("events", []):
        event_type = event.get("event_type")
        payload = event.get("payload") or {}
        if event_type == "skill_loaded":
            facts.skill_loaded = True
        elif event_type == "metrics_read":
            facts.metrics_read = True
        elif event_type == "diagnosed":
            facts.diagnosed = True
            diagnosis = str(payload.get("diagnosis") or "")
            if diagnosis:
                facts.diagnosis = diagnosis
                facts.cause = _cause_from_text(diagnosis) or facts.cause
        elif event_type == "action_executed":
            facts.verification = "none"
            facts.last_policy_rejected = None
        elif event_type in ("action_proposed", "approval_requested", "action_failed"):
            facts.last_policy_rejected = None
        elif event_type == "verification_passed":
            facts.verification = "passed"
        elif event_type == "verification_failed":
            facts.verification = "failed"
        elif event_type == "resolved":
            facts.resolved = True
        elif event_type == "escalated":
            facts.escalated = True
        elif event_type == "note" and payload.get("policy_rejected"):
            facts.last_policy_rejected = str(payload.get("reason") or "rejected by policy")


def extract_facts(messages: list[Message]) -> Facts:
    """Derive the mock agent's decision facts from the message history only."""
    facts = Facts()
    incident = _first_user_incident(messages)
    facts.incident_id = str(incident.get("incident_id", ""))
    facts.server_id = str(incident.get("server_id", ""))
    facts.incident_type = str(incident.get("incident_type", ""))

    calls_by_id: dict[str, ToolCall] = {}
    for message in messages:
        if message.role == "assistant":
            for call in message.tool_calls:
                calls_by_id[call.id] = call
        elif message.role == "tool":
            call = calls_by_id.get(message.tool_call_id or "")
            _apply_tool_result(facts, call, message.content)
        elif message.role == "user":
            data = _parse_json(message.content)
            if data.get("resume"):
                _apply_resume(facts, data)

    return facts


def _ladder(incident_type: str, cause: str | None) -> list[str]:
    specific = _ACTION_LADDERS.get((incident_type, cause))
    if specific is not None:
        return list(specific)
    return list(_ACTION_LADDER_BY_TYPE.get(incident_type, []))


_ACTION_LADDER_BY_TYPE = {
    "high_cpu": ["restart_service"],
    "disk_full": ["clear_logs", "expand_disk"],
    "service_down": ["restart_service"],
    "memory_leak": ["restart_service"],
}


class MockLLM:
    """Deterministic, stateless decision table driven by extracted facts."""

    def generate(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        facts = extract_facts(messages)
        next_index = (
            sum(len(message.tool_calls) for message in messages if message.role == "assistant") + 1
        )
        call_id = f"call_{next_index}"

        incident_id = facts.incident_id
        server_id = facts.server_id
        incident_type = facts.incident_type

        if not facts.skill_loaded:
            skill = _SKILL_BY_INCIDENT_TYPE.get(incident_type, "")
            return _call(call_id, "load_skill", {"name": skill})

        if not facts.metrics_read:
            return _call(
                call_id,
                "get_recent_metrics",
                {"server_id": server_id, "minutes": 15},
            )

        if not facts.diagnosed:
            diagnosis, confidence = _diagnose(incident_type, server_id, facts.metrics_result or {})
            return _call(
                call_id,
                "record_diagnosis",
                {
                    "incident_id": incident_id,
                    "diagnosis": diagnosis,
                    "confidence": confidence,
                },
            )

        if facts.resolved:
            return LLMResponse(text="Incident already resolved; no further action.")
        if facts.escalated:
            return LLMResponse(text="Incident escalated; no further action.")

        if facts.last_action_status in ("pending_approval", "approved", "awaiting_approval"):
            return LLMResponse(text="Waiting for human approval.")

        if facts.last_policy_rejected:
            return _call(
                call_id,
                "escalate_incident",
                {"incident_id": incident_id, "reason": facts.last_policy_rejected},
            )

        if facts.last_action_status == "executed" and facts.verification == "none":
            return _call(call_id, "check_recovery", {"server_id": server_id})

        if facts.verification == "passed":
            action = facts.last_action_name or "the action"
            cause = facts.cause or incident_type
            summary = f"{action} resolved the {cause} condition on {server_id}."
            return _call(
                call_id,
                "resolve_incident",
                {"incident_id": incident_id, "summary": summary},
            )

        if facts.verification == "insufficient":
            return _call(
                call_id,
                "escalate_incident",
                {
                    "incident_id": incident_id,
                    "reason": "no fresh metrics after the action",
                },
            )

        ladder = _ladder(incident_type, facts.cause)
        next_action = next((name for name in ladder if name not in facts.actions_tried), None)
        if next_action is None:
            return _call(
                call_id,
                "escalate_incident",
                {
                    "incident_id": incident_id,
                    "reason": "all remediation options exhausted",
                },
            )

        reason = (
            f"{next_action} for {incident_type} incident: "
            f"{facts.diagnosis or facts.cause or 'diagnosis'}."
        )
        return _call(
            call_id,
            "propose_action",
            {
                "incident_id": incident_id,
                "action_name": next_action,
                "params": {},
                "reason": reason,
            },
        )


def _call(call_id: str, name: str, args: dict) -> LLMResponse:
    return LLMResponse(tool_calls=[ToolCall(id=call_id, name=name, args=args)])


# --- Vertex AI (Gemini) implementation -------------------------------------

_SCHEMA_KEYS = {
    "type",
    "description",
    "properties",
    "required",
    "items",
    "enum",
    "format",
    "nullable",
    "minimum",
    "maximum",
    "min_items",
    "max_items",
    "min_length",
    "max_length",
    "pattern",
    "title",
    "default",
}


def _system_instruction(messages: list[Message]) -> str | None:
    parts = [
        message.content for message in messages if message.role == "system" and message.content
    ]
    return "\n\n".join(parts) if parts else None


def _tool_response_part(message: Message) -> types.Part:
    try:
        parsed: Any = json.loads(message.content)
    except (json.JSONDecodeError, TypeError):
        parsed = {"raw": message.content}
    return types.Part(
        function_response=types.FunctionResponse(
            name=message.name or "",
            response={"result": parsed},
        )
    )


def to_contents(messages: list[Message]) -> list[types.Content]:
    """Convert our messages into Gemini contents (system excluded, tool results merged)."""
    contents: list[types.Content] = []
    tool_parts: list[types.Part] = []

    def flush_tools() -> None:
        nonlocal tool_parts
        if tool_parts:
            contents.append(types.Content(role="user", parts=tool_parts))
            tool_parts = []

    for message in messages:
        if message.role == "system":
            continue
        if message.role == "tool":
            tool_parts.append(_tool_response_part(message))
            continue

        flush_tools()
        if message.role == "user":
            contents.append(types.Content(role="user", parts=[types.Part(text=message.content)]))
        elif message.role == "assistant":
            if message.raw is not None:
                contents.append(message.raw)
                continue
            parts: list[types.Part] = []
            if message.content:
                parts.append(types.Part(text=message.content))
            for call in message.tool_calls:
                parts.append(
                    types.Part(function_call=types.FunctionCall(name=call.name, args=call.args))
                )
            if parts:
                contents.append(types.Content(role="model", parts=parts))

    flush_tools()
    return contents


def _json_schema_to_schema(schema: dict) -> types.Schema:
    data = {key: value for key, value in schema.items() if key in _SCHEMA_KEYS}
    properties = data.get("properties")
    if isinstance(properties, dict):
        data["properties"] = {
            name: _json_schema_to_schema(value)
            for name, value in properties.items()
            if isinstance(value, dict)
        }
    items = data.get("items")
    if isinstance(items, dict):
        data["items"] = _json_schema_to_schema(items)
    return types.Schema(**data)


def _function_declaration(spec: ToolSpec) -> types.FunctionDeclaration:
    fields = getattr(types.FunctionDeclaration, "model_fields", {})
    if "parameters_json_schema" in fields:
        return types.FunctionDeclaration(
            name=spec.name,
            description=spec.description,
            parameters_json_schema=spec.parameters,
        )
    return types.FunctionDeclaration(
        name=spec.name,
        description=spec.description,
        parameters=_json_schema_to_schema(spec.parameters),
    )


def _tool_config(tools: list[ToolSpec]) -> list[types.Tool] | None:
    if not tools:
        return None
    declarations = [_function_declaration(spec) for spec in tools]
    return [types.Tool(function_declarations=declarations)]


def _is_transient_error(exc: BaseException) -> bool:
    code = getattr(exc, "code", None)
    if code in (429, 500, 503):
        return True
    status = getattr(exc, "status", None)
    return status in (
        "RESOURCE_EXHAUSTED",
        "INTERNAL",
        "UNAVAILABLE",
        "DEADLINE_EXCEEDED",
    )


def _is_timeout_error(exc: BaseException) -> bool:
    return isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower()


def _short_error(exc: BaseException) -> str:
    message = getattr(exc, "message", None) or str(exc)
    first_line = message.strip().splitlines()[0] if message.strip() else ""
    return first_line[:200] or type(exc).__name__


def _parse_response(response: types.GenerateContentResponse) -> LLMResponse:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        raise LLMError("empty or blocked response")
    content = getattr(candidates[0], "content", None)
    parts = getattr(content, "parts", None) if content is not None else None
    if not parts:
        raise LLMError("empty or blocked response")

    texts: list[str] = []
    tool_calls: list[ToolCall] = []
    for part in parts:
        function_call = getattr(part, "function_call", None)
        if function_call is not None:
            args = dict(getattr(function_call, "args", None) or {})
            tool_calls.append(
                ToolCall(
                    id=f"call_{len(tool_calls) + 1}",
                    name=getattr(function_call, "name", None) or "",
                    args=args,
                )
            )
            continue
        if getattr(part, "thought", False):
            continue
        text = getattr(part, "text", None)
        if text:
            texts.append(text)

    text_value = "\n".join(texts) if texts else None
    if not text_value and not tool_calls:
        raise LLMError("empty or blocked response")
    return LLMResponse(text=text_value, tool_calls=tool_calls, raw=content)


class VertexLLM:
    """Gemini on Vertex AI behind the LLMClient interface (ADC authentication)."""

    def __init__(self, client: genai.Client | None = None, model: str | None = None) -> None:
        settings = get_settings()
        self.model = model or settings.gemini_model
        self.location = settings.google_cloud_location
        self._timeout_ms = int(settings.llm_timeout_seconds * 1000)
        self._max_retries = settings.llm_max_retries
        self.last_usage: dict[str, int | None] | None = None

        if not self.model:
            raise ValueError("GEMINI_MODEL must be set for LLM_MODE=vertex")
        if client is None:
            if not settings.google_cloud_project:
                raise ValueError("GOOGLE_CLOUD_PROJECT must be set for LLM_MODE=vertex")
            client = genai.Client(
                vertexai=True,
                project=settings.google_cloud_project,
                location=self.location,
                http_options=types.HttpOptions(timeout=self._timeout_ms),
            )
        self._client = client

    def generate(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        contents = to_contents(messages)
        config = types.GenerateContentConfig(
            system_instruction=_system_instruction(messages),
            tools=_tool_config(tools),
            temperature=0.2,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        started = time.perf_counter()
        response = self._generate_with_retry(contents, config)
        latency_ms = (time.perf_counter() - started) * 1000
        parsed = _parse_response(response)

        usage = getattr(response, "usage_metadata", None)
        input_tokens = getattr(usage, "prompt_token_count", None) if usage else None
        output_tokens = getattr(usage, "candidates_token_count", None) if usage else None
        self.last_usage = {"input": input_tokens, "output": output_tokens}
        _LOGGER.info(
            "vertex llm: model=%s input_tokens=%s output_tokens=%s latency_ms=%.0f tool_calls=%d",
            self.model,
            input_tokens,
            output_tokens,
            latency_ms,
            len(parsed.tool_calls),
        )
        return parsed

    def _generate_with_retry(
        self,
        contents: list[types.Content],
        config: types.GenerateContentConfig,
    ) -> types.GenerateContentResponse:
        delay = 1.0
        retries = 0
        while True:
            try:
                return self._client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                )
            except genai_errors.APIError as exc:
                if retries >= self._max_retries or not _is_transient_error(exc):
                    raise LLMError(_short_error(exc)) from exc
                _LOGGER.warning(
                    "vertex llm transient error (%s); retry %d/%d in %.0fs",
                    getattr(exc, "code", None),
                    retries + 1,
                    self._max_retries,
                    delay,
                )
            except Exception as exc:
                if retries >= self._max_retries or not _is_timeout_error(exc):
                    raise LLMError(_short_error(exc)) from exc
                _LOGGER.warning(
                    "vertex llm timeout (%s); retry %d/%d in %.0fs",
                    type(exc).__name__,
                    retries + 1,
                    self._max_retries,
                    delay,
                )
            time.sleep(delay)
            delay *= 2
            retries += 1


def get_llm_client() -> LLMClient:
    """Return the configured LLM client."""
    mode = get_settings().llm_mode
    if mode == "mock":
        return MockLLM()
    if mode == "vertex":
        return VertexLLM()
    raise ValueError(f"unknown LLM_MODE: {mode!r}")

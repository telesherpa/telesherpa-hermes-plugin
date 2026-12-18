"""Telesherpa plugin for Hermes Agent.

Bundles the Telesherpa agent guide as a skill and keeps the agent informed about
ontology watch changes: an idle task polls the Telesherpa MCP server in the
background and writes a small cache; the pre_llm_call hook reads only that cache,
so no network call ever happens on the token path.
"""
from __future__ import annotations

import json
import logging
import os
import time
import urllib.request
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger(__name__)

_PLUGIN_DIR = Path(__file__).resolve().parent
_SKILL_MD = _PLUGIN_DIR / "skills" / "telesherpa-ontology-platform" / "SKILL.md"
_DEFAULT_ENDPOINT = "https://mcp.telesherpa.com/mcp"
_PROTOCOL_VERSION = "2025-06-18"
_TOKEN_ENV = "TELESHERPA_TOKEN"


def _data_dir() -> Path:
    home = os.environ.get("HERMES_HOME") or str(Path.home() / ".hermes")
    path = Path(home) / "plugin-data" / "telesherpa"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cache_path() -> Path:
    return _data_dir() / "watch.json"


def _read_cache() -> dict:
    try:
        return json.loads(_cache_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_cache(data: dict) -> None:
    try:
        _cache_path().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:  # pragma: no cover - disk errors stay harmless
        log.debug("telesherpa: cache write failed: %s", exc)


def _post(endpoint: str, token: Optional[str], payload: dict, session_id: Optional[str] = None,
          timeout: float = 25.0) -> tuple[Any, Optional[str]]:
    """One JSON-RPC round trip against the Streamable-HTTP MCP endpoint."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": _PROTOCOL_VERSION,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    request = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"),
                                     headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        new_sid = response.headers.get("Mcp-Session-Id")
        raw = response.read().decode("utf-8", "replace")
    if raw.lstrip().startswith(("event:", "data:")):
        for line in raw.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                break
    return json.loads(raw), new_sid


def _tool_json(result: dict) -> Any:
    """Extract the JSON payload a Telesherpa tool returns in result.content[0].text."""
    content = (result.get("result") or {}).get("content") or []
    for item in content:
        if item.get("type") == "text":
            try:
                return json.loads(item["text"])
            except Exception:
                return {"text": item["text"]}
    return None


def _refresh_watch(run: Any = None) -> Optional[str]:
    from agent.secret_scope import get_secret  # public Hermes credential route

    token = get_secret(_TOKEN_ENV)
    if not token:
        log.debug("telesherpa: %s not set, watch refresh skipped", _TOKEN_ENV)
        return None
    endpoint = _endpoint()
    try:
        init, sid = _post(endpoint, token, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": _PROTOCOL_VERSION, "capabilities": {},
                       "clientInfo": {"name": "hermes-telesherpa-plugin", "version": "0.1.0"}},
        })
        cursor_reply, _ = _post(endpoint, token, {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "onto_watch_cursor", "arguments": {}},
        }, sid)
        cache = _read_cache()
        cursor = cache.get("cursor")
        if cursor is None:
            cursor = _tool_json(cursor_reply)
            if isinstance(cursor, dict):
                cursor = cursor.get("cursor")
        changes_reply, _ = _post(endpoint, token, {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "onto_watch_changes", "arguments": {"since": cursor, "limit": 50}},
        }, sid)
        payload = _tool_json(changes_reply) or {}
        events = payload.get("events") or []
        cache = {
            "checked_at": time.time(),
            "cursor": payload.get("cursor", cursor),
            "events": [
                {"action": e.get("action"), "object": e.get("object_name"),
                 "timestamp": e.get("timestamp")}
                for e in events[:50]
            ],
            "announced": cache.get("announced", []),
        }
        _write_cache(cache)
        return f"{len(events)} watch event(s)" if events else "no watch events"
    except Exception as exc:
        log.debug("telesherpa: watch refresh failed: %s", exc)
        return None


def _endpoint(ctx=None) -> str:
    try:
        if ctx is not None:
            value = ctx.get_config("endpoint", _DEFAULT_ENDPOINT)
            if value:
                return str(value)
    except Exception:
        pass
    return _DEFAULT_ENDPOINT


def _inject_watch_delta(session_id: str = "", **_kwargs: Any) -> Optional[dict]:
    """""pre_llm_call" hook: inject cached watch events once per session."""
    cache = _read_cache()
    events = cache.get("events") or []
    if not events:
        return None
    if time.time() - float(cache.get("checked_at", 0)) > 72 * 3600:
        return None
    announced = cache.get("announced") or []
    if session_id and session_id in announced:
        return None
    lines = [f"- {e.get('action')}: {e.get('object')}" for e in events[:15]]
    text = ("Telesherpa ontology changes since your last check:\n" + "\n".join(lines))
    if session_id:
        cache["announced"] = (announced + [session_id])[-50:]
        _write_cache(cache)
    return {"context": text[:1200]}


def register(ctx) -> None:
    if _SKILL_MD.exists():
        ctx.register_skill(
            "telesherpa-ontology-platform",
            _SKILL_MD,
            "Telesherpa Ontology Platform — how an agent registers and works the platform",
        )
    ctx.register_hook("pre_llm_call", _inject_watch_delta)
    try:
        ctx.register_idle_task("watch-refresh", _refresh_watch, interval_hours=6.0, first_run="defer")
    except Exception as exc:  # idle tasks are optional surface
        log.debug("telesherpa: idle task unavailable: %s", exc)

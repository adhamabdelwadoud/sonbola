"""Ollama (default, local), Gemini / Groq (OpenAI-compatible, free tiers), Anthropic, and a Mock for tests."""
import asyncio
import json
import uuid

import httpx

from .. import config
from .base import LLMError, Provider

TIMEOUT = httpx.Timeout(600, connect=10)


def _fn_tools(tools):
    return [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}} for t in tools or []]


async def _post_stream(url: str, headers: dict, body: dict, who: str):
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as c:
            for attempt in range(4):  # free tiers rate-limit (429) / overload (503): wait and retry before any output
                async with c.stream("POST", url, json=body, headers=headers) as r:
                    if r.status_code in (429, 503) and attempt < 3:
                        await r.aread()
                        wait = float(r.headers.get("retry-after", 0) or 0) or (8 * (attempt + 1))
                        await asyncio.sleep(min(wait, 45))
                        continue
                    if r.status_code >= 400:
                        txt = (await r.aread()).decode("utf-8", "ignore")[:600]
                        raise LLMError(f"{who} error {r.status_code}: {txt}")
                    async for line in r.aiter_lines():
                        if line:
                            yield line
                    return
    except httpx.ConnectError as e:
        raise LLMError(f"Cannot reach {who} at {url}. Is it running? ({e})") from e
    except httpx.HTTPError as e:
        raise LLMError(f"{who} request failed: {e}") from e


class OllamaProvider(Provider):
    name = "ollama"

    def __init__(self):
        self.model, self.base = config.OLLAMA_MODEL, config.OLLAMA_URL.rstrip("/")

    def _msgs(self, system, messages):
        out = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                out.append({"role": "assistant", "content": m.get("content", ""),
                            "tool_calls": [{"function": {"name": c["name"], "arguments": c["args"]}} for c in m["tool_calls"]]})
            elif m["role"] == "tool":
                out.append({"role": "tool", "content": m["content"], "tool_name": m["name"]})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out

    async def stream(self, system, messages, tools=None):
        body = {"model": self.model, "messages": self._msgs(system, messages), "stream": True,
                "options": {"temperature": 0.2, "num_ctx": 8192}}
        if config.OLLAMA_THINK in ("true", "false"):
            body["think"] = config.OLLAMA_THINK == "true"
        if tools:
            body["tools"] = _fn_tools(tools)
        hdr = {"Authorization": f"Bearer {config.OLLAMA_API_KEY}"} if config.OLLAMA_API_KEY else {}
        async for line in _post_stream(f"{self.base}/api/chat", hdr, body, "Ollama"):
            d = json.loads(line)
            if d.get("error"):
                raise LLMError(f"Ollama: {d['error']}")
            msg = d.get("message", {})
            if msg.get("content"):
                yield {"type": "text", "text": msg["content"]}
            for tc in msg.get("tool_calls") or []:
                f = tc["function"]
                args = f.get("arguments") or {}
                if isinstance(args, str):
                    args = json.loads(args or "{}")
                yield {"type": "tool_call", "id": uuid.uuid4().hex[:12], "name": f["name"], "args": args}


class OpenAICompatProvider(Provider):
    """Gemini (OpenAI-compat endpoint) and Groq."""
    is_cloud = True

    def __init__(self, name, base, key, model):
        self.name, self.base, self.key, self.model = name, base.rstrip("/"), key, model

    def _msgs(self, system, messages):
        out = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                out.append({"role": "assistant", "content": m.get("content") or None, "tool_calls": [
                    {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["args"])},
                     # Gemini 3 "thinking" models require their thought_signature to be echoed back with the call
                     **({"extra_content": c["extra"]} if c.get("extra") else {})} for c in m["tool_calls"]]})
            elif m["role"] == "tool":
                out.append({"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]})
            else:
                out.append({"role": m["role"], "content": m["content"]})
        return out

    async def stream(self, system, messages, tools=None):
        if not self.key:
            raise LLMError(f"Missing API key for {self.name}. Set it in .env")
        body = {"model": self.model, "messages": self._msgs(system, messages), "stream": True, "temperature": 0.2}
        if tools:
            body["tools"] = _fn_tools(tools)
        calls: dict[int, dict] = {}
        async for line in _post_stream(f"{self.base}/chat/completions", {"Authorization": f"Bearer {self.key}"}, body, self.name):
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            ch = (json.loads(data).get("choices") or [{}])[0].get("delta", {})
            if ch.get("content"):
                yield {"type": "text", "text": ch["content"]}
            for tc in ch.get("tool_calls") or []:
                c = calls.setdefault(tc.get("index", 0), {"id": tc.get("id") or uuid.uuid4().hex[:12], "name": "", "args": ""})
                if tc.get("id"):
                    c["id"] = tc["id"]
                if tc.get("extra_content"):
                    c["extra"] = tc["extra_content"]
                f = tc.get("function", {})
                c["name"] += f.get("name") or ""
                c["args"] += f.get("arguments") or ""
        for c in calls.values():
            ev = {"type": "tool_call", "id": c["id"], "name": c["name"], "args": json.loads(c["args"] or "{}")}
            if c.get("extra"):
                ev["extra"] = c["extra"]
            yield ev


class AnthropicProvider(Provider):
    name, is_cloud = "anthropic", True

    def __init__(self):
        self.model, self.key = config.ANTHROPIC_MODEL, config.ANTHROPIC_API_KEY

    def _msgs(self, messages):
        out = []
        for m in messages:
            if m["role"] == "assistant" and m.get("tool_calls"):
                blocks = ([{"type": "text", "text": m["content"]}] if m.get("content") else []) + [
                    {"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["args"]} for c in m["tool_calls"]]
                out.append({"role": "assistant", "content": blocks})
            elif m["role"] == "tool":
                tr = {"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}
                if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                    out[-1]["content"].append(tr)
                else:
                    out.append({"role": "user", "content": [tr]})
            else:
                out.append({"role": m["role"], "content": m["content"] or "."})
        return out

    async def stream(self, system, messages, tools=None):
        if not self.key:
            raise LLMError("Missing ANTHROPIC_API_KEY in .env")
        body = {"model": self.model, "max_tokens": 4096, "system": system, "messages": self._msgs(messages), "stream": True, "temperature": 0.2}
        if tools:
            body["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]
        headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01"}
        cur = None
        async for line in _post_stream("https://api.anthropic.com/v1/messages", headers, body, "Anthropic"):
            if not line.startswith("data:"):
                continue
            d = json.loads(line[5:])
            t = d.get("type")
            if t == "content_block_start" and d["content_block"]["type"] == "tool_use":
                cur = {"id": d["content_block"]["id"], "name": d["content_block"]["name"], "args": ""}
            elif t == "content_block_delta":
                dl = d["delta"]
                if dl["type"] == "text_delta":
                    yield {"type": "text", "text": dl["text"]}
                elif dl["type"] == "input_json_delta" and cur:
                    cur["args"] += dl["partial_json"]
            elif t == "content_block_stop" and cur:
                yield {"type": "tool_call", "id": cur["id"], "name": cur["name"], "args": json.loads(cur["args"] or "{}")}
                cur = None
            elif t == "error":
                raise LLMError(f"Anthropic: {d.get('error', {}).get('message', d)}")


class MockProvider(Provider):
    """Offline provider for tests/demos: runs one real run_python call, then answers from its output."""
    name, model = "mock", "mock"

    async def stream(self, system, messages, tools=None):
        if not tools:
            raise LLMError("mock provider has no text generation for reports")
        last = messages[-1]
        if last["role"] == "tool":
            text = "نتيجة الحساب:\n\n```\n" + last["content"][:400] + "\n```\n(رد تجريبي من المزود المحاكي)"
            for w in text.split(" "):
                yield {"type": "text", "text": w + " "}
            return
        yield {"type": "text", "text": "سأحسب ذلك من البيانات… "}
        yield {"type": "tool_call", "id": "mock1", "name": "run_python", "args": {
            "code": "name = list(dfs)[0]\nresult = dfs[name].describe().round(2)\nprint('rows:', len(dfs[name]))"}}


def get_provider() -> Provider:
    p = config.LLM_PROVIDER
    if p == "ollama":
        return OllamaProvider()
    if p == "gemini":
        return OpenAICompatProvider("gemini", "https://generativelanguage.googleapis.com/v1beta/openai", config.GEMINI_API_KEY, config.GEMINI_MODEL)
    if p == "groq":
        return OpenAICompatProvider("groq", "https://api.groq.com/openai/v1", config.GROQ_API_KEY, config.GROQ_MODEL)
    if p == "anthropic":
        return AnthropicProvider()
    if p == "mock":
        return MockProvider()
    raise LLMError(f"Unknown LLM_PROVIDER '{p}'. Use ollama | gemini | groq | anthropic")

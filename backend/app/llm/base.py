"""Provider-agnostic LLM interface.

Internal message format (OpenAI-like):
  {"role":"user","content":str}
  {"role":"assistant","content":str,"tool_calls":[{"id","name","args":dict}]}
  {"role":"tool","tool_call_id":str,"name":str,"content":str}
A provider's `stream(system, messages, tools)` yields:
  {"type":"text","text":str}  and  {"type":"tool_call","id","name","args"}
"""


class LLMError(Exception):
    pass


class Provider:
    name = "base"
    is_cloud = False
    model = ""

    async def stream(self, system: str, messages: list[dict], tools: list[dict] | None = None):
        raise NotImplementedError
        yield  # pragma: no cover

"""
Code Documentation Agent - Using Groq (Free)
"""

import json
import os
import random
import time
from datetime import datetime
from typing import Optional, Callable

try:
    from groq import Groq
except ImportError:
    Groq = None

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

from state.machine import StateMachine, State, Event
from agent.schemas import ToolCall
from observability.logger import RunManager

MAX_STEPS    = int(os.getenv("MAX_STEPS", "10"))
TOOL_TIMEOUT = int(os.getenv("TOOL_TIMEOUT", "30"))

SYSTEM_PROMPT = """You are a Code Documentation Agent. Your ONLY job is:
1. Call parse_code tool to parse the provided source code.
2. Call generate_documentation tool with the parsed result.
3. Return the final documentation to the user.

Rules:
- You MUST call parse_code first, then generate_documentation.
- Do NOT call any tool more than once unless there was an error.
- After generate_documentation succeeds, output ONLY the rendered documentation content.
- You may ONLY use these tools: parse_code, generate_documentation.
"""


class DocAgent:
    def __init__(self, api_key: Optional[str] = None, provider: str = "Groq"):
        self.provider = provider
        if provider == "Groq":
            if Groq is None:
                raise ImportError("groq package not installed. Run: pip install groq")
            key = api_key or os.getenv("GROQ_API_KEY", "")
            self.client = Groq(api_key=key)
            self.model = "llama-3.3-70b-versatile"
        elif provider == "OpenAI":
            if OpenAI is None:
                raise ImportError("openai package not installed. Run: pip install openai")
            key = api_key or os.getenv("OPENAI_API_KEY", "")
            self.client = OpenAI(api_key=key)
            self.model = "gpt-4o"
        elif provider == "Google Gemini":
             if OpenAI is None:
                 raise ImportError("openai package not installed. Run: pip install openai")
             key = api_key or os.getenv("GOOGLE_GEMINI_API_KEY", "")
             self.client = OpenAI(api_key=key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/")
             self.model = "gemini-2.5-flash"
        else:
             raise ValueError(f"Unknown provider: {provider}")

    def run(
        self,
        code: str,
        language: str = "python",
        filename: str = "main.py",
        output_format: str = "markdown",
        seed: int = 42,
        scenario: str = "default",
        on_state_change: Optional[Callable] = None,
        on_tool_call: Optional[Callable] = None,
        on_message: Optional[Callable] = None,
        stop_flag: Optional[Callable] = None,
    ) -> dict:

        random.seed(seed)

        from tools import TOOL_SCHEMAS, TOOL_ALLOWLIST, TOOL_REGISTRY

        sm = StateMachine()
        rm = RunManager(seed=seed, scenario=scenario,
                        language=language, output_format=output_format)

        def _state(event: Event, note: str = ""):
            prev = sm.current_state
            sm.trigger(event, note)
            rm.log_state_transition(prev.value, event.value, sm.current_state.value, note)
            if on_state_change:
                on_state_change(sm.current_state.value, sm.to_dict())

        def _msg(role: str, content: str):
            rm.log_agent_message(role, content)
            if on_message:
                on_message(role, content)

        import copy
        groq_tools = []
        for t in TOOL_SCHEMAS:
            schema = copy.deepcopy(t["input_schema"])
            if t["name"] == "parse_code":
                schema["properties"].pop("code", None)
                if "code" in schema.get("required", []):
                    schema["required"].remove("code")
            elif t["name"] == "generate_documentation":
                schema["properties"].pop("parsed_code", None)
                if "parsed_code" in schema.get("required", []):
                    schema["required"].remove("parsed_code")

            groq_tools.append({
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": schema,
                }
            })

        try:
            _state(Event.START, "Agent run started")

            user_content = (
                f"Generate documentation for the following {language} code.\n"
                f"File: {filename}\n"
                f"Output format: {output_format}\n\n"
                f"```{language}\n{code}\n```"
            )
            _msg("user", user_content)

            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content}
            ]
            steps = 0
            final_doc = ""
            parse_result = None

            while steps < MAX_STEPS:
                if stop_flag and stop_flag():
                    raise RuntimeError("Run stopped by user.")

                steps += 1

                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "max_tokens": 4096,
                }
                
                if groq_tools:
                    kwargs["tools"] = groq_tools
                    kwargs["tool_choice"] = "auto"
                    
                if self.provider == "Google Gemini":
                    # Remove tool_choice for gemini compatibility via OpenAI client
                    if "tool_choice" in kwargs:
                        del kwargs["tool_choice"]

                response = self.client.chat.completions.create(**kwargs)

                msg = response.choices[0].message
                tool_calls = msg.tool_calls or []

                if msg.content:
                    _msg("assistant", msg.content)
                    final_doc = msg.content

                # FORCE SEQUENTIAL: Only process the first tool call
                if len(tool_calls) > 1:
                    tool_calls = tool_calls[:1]

                messages.append({
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        } for tc in tool_calls
                    ] if tool_calls else []
                })

                if not tool_calls:
                    break

                for tc in tool_calls:
                    tool_name = tc.function.name

                    if tool_name not in TOOL_ALLOWLIST:
                        raise ValueError(f"Tool '{tool_name}' not in allowlist.")

                    if tool_name == "parse_code":
                        try:
                            _state(Event.PARSE_COMPLETE, "Code parser tool called")
                            _state(Event.ANALYZE_DONE, "Agent analyzing parsed code")
                        except ValueError as e:
                            # If agent loops back to Parse Code while already generating,
                            # safely reset the machine logic to start a new sequence
                            sm.reset()
                            _state(Event.START, "Agent restarted analysis")
                            _state(Event.PARSE_COMPLETE, "Code parser tool called")
                            _state(Event.ANALYZE_DONE, "Agent analyzing parsed code")
                    elif tool_name == "generate_documentation":
                        try:
                            _state(Event.GENERATE_DONE, "Doc generator tool called")
                        except ValueError:
                            pass

                    try:
                        tool_input = json.loads(tc.function.arguments)
                    except Exception:
                        tool_input = {}

                    # forceful injection to bypass LLM echoing errors
                    if tool_name == "parse_code":
                        tool_input["code"] = code
                        tool_input["language"] = language
                        tool_input["filename"] = filename
                    elif tool_name == "generate_documentation":
                        tool_input["output_format"] = output_format
                        if parse_result:
                            tool_input["parsed_code"] = parse_result

                    if on_tool_call:
                        on_tool_call(tool_name, tool_input, None)

                    t0 = time.time()
                    try:
                        fn = TOOL_REGISTRY[tool_name]
                        result = fn(tool_input, timeout=TOOL_TIMEOUT)
                        duration = (time.time() - t0) * 1000

                        tool_record = ToolCall(
                            tool_name=tool_name,
                            input=tool_input,
                            output=result,
                            duration_ms=round(duration, 2),
                            success=True,
                            timestamp=datetime.utcnow().isoformat(),
                        )

                        if tool_name == "parse_code":
                            parse_result = result.get("result", {})
                        elif tool_name == "generate_documentation":
                            final_doc = result.get("result", {}).get("rendered_content", "")

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": json.dumps(result),
                        })

                    except Exception as e:
                        duration = (time.time() - t0) * 1000
                        tool_record = ToolCall(
                            tool_name=tool_name,
                            input=tool_input,
                            output=None,
                            duration_ms=round(duration, 2),
                            success=False,
                            error=str(e),
                            timestamp=datetime.utcnow().isoformat(),
                        )
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": f"ERROR: {e}",
                        })

                    rm.log_tool_call(tool_record)
                    if on_tool_call:
                        on_tool_call(tool_name, tool_input, tool_record.output)

                    if final_doc:
                        break

                if sm.current_state == State.DONE:
                    break

            metrics = _compute_metrics(
                parse_result=parse_result,
                tool_calls=rm.record.tool_calls,
                steps=steps,
                final_doc=final_doc,
                sm=sm,
            )

            rm.finish(success=True, final_doc=final_doc, metrics=metrics)
            return {
                "success": True,
                "final_doc": final_doc,
                "metrics": metrics,
                "run_id": rm.run_id,
                "state": sm.to_dict(),
                "error": None,
            }

        except Exception as e:
            try:
                if sm.current_state not in (State.DONE, State.ERROR, State.IDLE):
                    sm.trigger(Event.ERROR_OCCURRED, str(e))
                    if on_state_change:
                        on_state_change(sm.current_state.value, sm.to_dict())
            except Exception:
                pass

            rm.finish(success=False, error=str(e))
            return {
                "success": False,
                "final_doc": "",
                "metrics": {},
                "run_id": rm.run_id,
                "state": sm.to_dict(),
                "error": str(e),
            }


def _compute_metrics(parse_result, tool_calls, steps, final_doc, sm) -> dict:
    total_fns = 0
    documented_fns = 0
    if parse_result:
        fns = parse_result.get("functions", [])
        total_fns += len(fns)
        documented_fns += sum(1 for f in fns if f.get("docstring"))
        for cls in parse_result.get("classes", []):
            methods = cls.get("methods", [])
            total_fns += len(methods)
            documented_fns += sum(1 for m in methods if m.get("docstring"))
    coverage = round((documented_fns / total_fns * 100) if total_fns > 0 else 100.0, 1)

    tool_success = [tc for tc in tool_calls if tc.success]
    schema_validity = round(len(tool_success) / len(tool_calls) * 100 if tool_calls else 0.0, 1)
    parse_success = 1 if (parse_result and parse_result.get("parse_success")) else 0

    return {
        "documentation_coverage_pct": coverage,
        "schema_validity_rate_pct": schema_validity,
        "parse_success": bool(parse_success),
        "agent_steps": steps,
        "total_tool_calls": len(tool_calls),
        "doc_length_chars": len(final_doc),
    }
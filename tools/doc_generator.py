"""
Doc Generator Tool
Takes ParseCodeOutput and produces structured documentation
in Markdown, JSON, or HTML format.
"""

import json
import time
from typing import List, Optional

from agent.schemas import (
    GenerateDocInput, GenerateDocOutput,
    ParseCodeOutput, FunctionDoc, ClassDoc, ParameterInfo, FunctionInfo, ClassInfo
)


TOOL_SCHEMA = {
    "name": "generate_documentation",
    "description": (
        "Generate structured documentation from parsed code. "
        "Supports Markdown, JSON, and HTML output formats."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "parsed_code": {
                "type": "object",
                "description": "ParseCodeOutput object from parse_code tool"
            },
            "output_format": {
                "type": "string",
                "enum": ["markdown", "json", "html"],
                "description": "Output format"
            },
            "include_examples": {
                "type": "boolean",
                "description": "Whether to include usage examples"
            },
            "doc_style": {
                "type": "string",
                "enum": ["google", "numpy", "sphinx"],
                "description": "Documentation style"
            },
        },
        "required": ["parsed_code"],
    },
}


# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────

def _build_signature(fn: FunctionInfo) -> str:
    params = []
    for p in fn.parameters:
        part = p.name
        if p.type_hint:
            part += f": {p.type_hint}"
        if p.default:
            part += f" = {p.default}"
        params.append(part)
    sig = f"{'async ' if fn.is_async else ''}{fn.name}({', '.join(params)})"
    if fn.return_type:
        sig += f" -> {fn.return_type}"
    return sig


def _describe_function(fn: FunctionInfo, include_examples: bool) -> FunctionDoc:
    # Use existing docstring as description if available
    desc = fn.docstring or f"Performs the {fn.name} operation."

    # Build example
    example = None
    if include_examples:
        sample_args = []
        for p in fn.parameters:
            if p.name in ("self", "cls"):
                continue
            if p.type_hint == "str":
                sample_args.append(f'"{p.name}_value"')
            elif p.type_hint in ("int", "float"):
                sample_args.append("0")
            elif p.type_hint == "bool":
                sample_args.append("True")
            else:
                sample_args.append(f"{p.name}")
        example = f"result = {fn.name}({', '.join(sample_args)})"

    return FunctionDoc(
        name=fn.name,
        signature=_build_signature(fn),
        description=desc,
        parameters=[p for p in fn.parameters if p.name not in ("self", "cls")],
        returns=fn.return_type or "None",
        example=example,
        notes=f"Complexity: {fn.complexity}" if fn.complexity > 3 else "",
    )


def _describe_class(cls: ClassInfo, include_examples: bool) -> ClassDoc:
    desc = cls.docstring or f"Class representing a {cls.name} object."
    methods = [_describe_function(m, include_examples)
               for m in cls.methods if not m.name.startswith("__")]
    init = next((m for m in cls.methods if m.name == "__init__"), None)
    ctor = _describe_function(init, include_examples) if init else None

    return ClassDoc(
        name=cls.name,
        description=desc,
        constructor_doc=ctor,
        methods=methods,
        attributes=cls.attributes,
    )


def _coverage(parsed: ParseCodeOutput, docs: GenerateDocOutput) -> float:
    total = len(parsed.functions) + sum(len(c.methods) for c in parsed.classes)
    if total == 0:
        return 100.0
    documented = sum(1 for f in parsed.functions if f.docstring) + \
                 sum(1 for c in parsed.classes for m in c.methods if m.docstring)
    return round((documented / total) * 100, 1)


# ──────────────────────────────────────────────────────────────────
# Renderers
# ──────────────────────────────────────────────────────────────────

def _render_markdown(doc: GenerateDocOutput) -> str:
    lines = []
    lines.append(f"# {doc.module_name} Documentation\n")
    lines.append(f"**Language:** {doc.language}  ")
    lines.append(f"**Coverage:** {doc.coverage_percent}%\n")

    if doc.module_description:
        lines.append(f"{doc.module_description}\n")

    if doc.functions:
        lines.append("---\n## Functions\n")
        for fn in doc.functions:
            lines.append(f"### `{fn.name}`\n")
            lines.append(f"```\n{fn.signature}\n```\n")
            lines.append(f"{fn.description}\n")
            if fn.parameters:
                lines.append("**Parameters:**\n")
                for p in fn.parameters:
                    type_str = f" *({p.type_hint})*" if p.type_hint else ""
                    default_str = f" — default: `{p.default}`" if p.default else ""
                    lines.append(f"- `{p.name}`{type_str}{default_str}")
                lines.append("")
            lines.append(f"**Returns:** `{fn.returns}`\n")
            if fn.example:
                lines.append(f"**Example:**\n```python\n{fn.example}\n```\n")
            if fn.notes:
                lines.append(f"> ⚠️ {fn.notes}\n")

    if doc.classes:
        lines.append("---\n## Classes\n")
        for cls in doc.classes:
            bases_str = f"({', '.join([])})" if not hasattr(cls, 'bases') else ""
            lines.append(f"### `{cls.name}`\n")
            lines.append(f"{cls.description}\n")
            if cls.attributes:
                lines.append(f"**Attributes:** {', '.join(f'`{a}`' for a in cls.attributes)}\n")
            if cls.constructor_doc:
                lines.append("**Constructor:**\n")
                lines.append(f"```\n{cls.constructor_doc.signature}\n```\n")
            if cls.methods:
                lines.append("**Methods:**\n")
                for m in cls.methods:
                    lines.append(f"#### `{m.name}`\n")
                    lines.append(f"```\n{m.signature}\n```\n")
                    lines.append(f"{m.description}\n")
                    if m.example:
                        lines.append(f"```python\n{m.example}\n```\n")

    return "\n".join(lines)


def _render_html(doc: GenerateDocOutput) -> str:
    md = _render_markdown(doc)
    # Simple Markdown → HTML conversion
    html = md.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Headers
    for level in range(4, 0, -1):
        import re
        html = re.sub(rf'^{"#" * level} (.+)$', rf'<h{level}>\1</h{level}>', html, flags=re.MULTILINE)
    # Code blocks
    html = re.sub(r'```(?:\w+)?\n(.*?)```', r'<pre><code>\1</code></pre>', html, flags=re.DOTALL)
    # Bold
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    # Italic
    html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)
    # Inline code
    html = re.sub(r'`(.+?)`', r'<code>\1</code>', html)
    # Paragraphs
    html = re.sub(r'\n\n+', '</p><p>', html)
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{doc.module_name} Docs</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; line-height: 1.6; }}
  h1 {{ border-bottom: 3px solid #0A7E8C; padding-bottom: 8px; }}
  h2 {{ border-bottom: 1px solid #ddd; margin-top: 2em; }}
  h3 {{ color: #0A7E8C; }}
  code {{ background: #f4f4f4; padding: 2px 6px; border-radius: 4px; }}
  pre {{ background: #1B3A4B; color: #04D9C4; padding: 16px; border-radius: 8px; overflow-x: auto; }}
  pre code {{ background: none; color: inherit; padding: 0; }}
  blockquote {{ border-left: 4px solid #F0A500; padding-left: 12px; color: #666; }}
</style>
</head>
<body>
<p>{html}</p>
</body>
</html>"""


# ──────────────────────────────────────────────────────────────────
# Public entry point
# ──────────────────────────────────────────────────────────────────

def run_generate_documentation(inp: dict, timeout: int = 30) -> dict:
    start = time.time()
    try:
        parsed_raw = inp.get("parsed_code", {})
        parsed = ParseCodeOutput.from_dict(parsed_raw) if isinstance(parsed_raw, dict) else parsed_raw

        req = GenerateDocInput(
            parsed_code=parsed,
            output_format=inp.get("output_format", "markdown"),
            include_examples=inp.get("include_examples", True),
            doc_style=inp.get("doc_style", "google"),
        )

        fn_docs = [_describe_function(f, req.include_examples) for f in parsed.functions]
        cls_docs = [_describe_class(c, req.include_examples) for c in parsed.classes]

        module_name = parsed.filename.replace(".py", "").replace(".js", "").replace(".java", "")

        result = GenerateDocOutput(
            module_name=module_name,
            language=parsed.language,
            doc_format=req.output_format,
            module_description=parsed.module_docstring or f"Module: {module_name}",
            functions=fn_docs,
            classes=cls_docs,
            generation_success=True,
        )

        # Coverage
        result.coverage_percent = _coverage(parsed, result)

        # Render
        if req.output_format == "markdown":
            result.rendered_content = _render_markdown(result)
        elif req.output_format == "html":
            result.rendered_content = _render_html(result)
        elif req.output_format == "json":
            result.rendered_content = result.model_dump_json(indent=2)

    except Exception as e:
        result = GenerateDocOutput(
            module_name="unknown",
            language="unknown",
            doc_format="markdown",
            generation_success=False,
            error_message=str(e),
        )

    duration = (time.time() - start) * 1000
    return {"result": result.model_dump(), "duration_ms": round(duration, 2)}

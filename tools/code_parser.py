"""
Code Parser Tool
Parses source code using Python AST (for Python) or regex heuristics
for JavaScript/Java. Returns structured ParseCodeOutput.
"""

import ast
import re
import time
from datetime import datetime
from typing import List, Optional

from agent.schemas import (
    ParseCodeInput, ParseCodeOutput,
    FunctionInfo, ClassInfo, ParameterInfo
)


# ──────────────────────────────────────────────────────────────────
# Tool schema (used by Claude API)
# ──────────────────────────────────────────────────────────────────

TOOL_SCHEMA = {
    "name": "parse_code",
    "description": (
        "Parse source code and extract structural information: "
        "functions, classes, parameters, return types, docstrings, imports."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "code":     {"type": "string", "description": "Source code to parse"},
            "language": {"type": "string", "enum": ["python", "javascript", "java"],
                         "description": "Programming language"},
            "filename": {"type": "string", "description": "Filename for context"},
        },
        "required": ["code"],
    },
}


# ──────────────────────────────────────────────────────────────────
# Python Parser (AST-based)
# ──────────────────────────────────────────────────────────────────

def _parse_python(code: str, filename: str) -> ParseCodeOutput:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return ParseCodeOutput(
            language="python", filename=filename,
            total_lines=len(code.splitlines()),
            parse_success=False, error_message=str(e)
        )

    functions: List[FunctionInfo] = []
    classes: List[ClassInfo] = []
    imports: List[str] = []
    module_docstring: Optional[str] = ast.get_docstring(tree)

    for node in ast.walk(tree):
        # Imports
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.append(ast.unparse(node))

    # Top-level functions and classes
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_extract_function(node))
        elif isinstance(node, ast.ClassDef):
            classes.append(_extract_class(node))

    return ParseCodeOutput(
        language="python", filename=filename,
        functions=functions, classes=classes,
        imports=imports, module_docstring=module_docstring,
        total_lines=len(code.splitlines()),
        parse_success=True,
    )


def _extract_function(node) -> FunctionInfo:
    params = []
    args = node.args
    all_args = args.posonlyargs + args.args + args.kwonlyargs
    if args.vararg:
        all_args.append(args.vararg)
    if args.kwarg:
        all_args.append(args.kwarg)

    defaults_offset = len(all_args) - len(args.defaults)
    for i, arg in enumerate(all_args):
        default = None
        if i >= defaults_offset:
            try:
                default = ast.unparse(args.defaults[i - defaults_offset])
            except Exception:
                pass
        annotation = ast.unparse(arg.annotation) if arg.annotation else None
        params.append(ParameterInfo(
            name=arg.arg,
            type_hint=annotation,
            default=default,
        ))

    return_type = None
    if node.returns:
        try:
            return_type = ast.unparse(node.returns)
        except Exception:
            pass

    docstring = ast.get_docstring(node)
    decorators = [ast.unparse(d) for d in node.decorator_list]

    # Estimate cyclomatic complexity (count branches)
    branches = sum(1 for n in ast.walk(node)
                   if isinstance(n, (ast.If, ast.For, ast.While, ast.ExceptHandler,
                                     ast.With, ast.Assert, ast.comprehension)))

    return FunctionInfo(
        name=node.name,
        parameters=params,
        return_type=return_type,
        docstring=docstring,
        decorators=decorators,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        line_number=node.lineno,
        complexity=1 + branches,
    )


def _extract_class(node) -> ClassInfo:
    bases = [ast.unparse(b) for b in node.bases]
    docstring = ast.get_docstring(node)
    methods = []
    attributes = []

    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(_extract_function(child))
        elif isinstance(child, ast.Assign):
            for target in child.targets:
                try:
                    attributes.append(ast.unparse(target))
                except Exception:
                    pass

    return ClassInfo(
        name=node.name,
        bases=bases,
        docstring=docstring,
        methods=methods,
        attributes=attributes,
        line_number=node.lineno,
    )


# ──────────────────────────────────────────────────────────────────
# JavaScript / Java Parser (regex heuristics)
# ──────────────────────────────────────────────────────────────────

def _parse_javascript(code: str, filename: str) -> ParseCodeOutput:
    functions = []
    classes = []

    # Match function declarations and arrow functions
    fn_patterns = [
        r'(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)',
        r'(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\(([^)]*)\)\s*=>',
        r'(\w+)\s*:\s*(?:async\s+)?function\s*\(([^)]*)\)',
    ]
    for pattern in fn_patterns:
        for m in re.finditer(pattern, code):
            params = [ParameterInfo(name=p.strip()) for p in m.group(2).split(',') if p.strip()]
            functions.append(FunctionInfo(name=m.group(1), parameters=params))

    # Match class definitions
    for m in re.finditer(r'class\s+(\w+)(?:\s+extends\s+(\w+))?', code):
        bases = [m.group(2)] if m.group(2) else []
        classes.append(ClassInfo(name=m.group(1), bases=bases))

    imports = re.findall(r'(?:import|require)\s*[(\'"](.*?)[\'")]', code)

    return ParseCodeOutput(
        language="javascript", filename=filename,
        functions=functions, classes=classes,
        imports=imports,
        total_lines=len(code.splitlines()),
        parse_success=True,
    )


def _parse_java(code: str, filename: str) -> ParseCodeOutput:
    functions = []
    classes = []

    # Match method declarations
    method_pattern = r'(?:public|private|protected|static|\s)*\s+(\w+)\s+(\w+)\s*\(([^)]*)\)'
    for m in re.finditer(method_pattern, code):
        return_type = m.group(1)
        name = m.group(2)
        if name in ('if', 'for', 'while', 'switch', 'catch'):
            continue
        params = []
        for param in m.group(3).split(','):
            parts = param.strip().split()
            if len(parts) >= 2:
                params.append(ParameterInfo(name=parts[-1], type_hint=parts[-2]))
        functions.append(FunctionInfo(name=name, parameters=params, return_type=return_type))

    # Match class declarations
    for m in re.finditer(r'class\s+(\w+)(?:\s+extends\s+(\w+))?', code):
        bases = [m.group(2)] if m.group(2) else []
        classes.append(ClassInfo(name=m.group(1), bases=bases))

    imports = re.findall(r'import\s+([\w.]+);', code)

    return ParseCodeOutput(
        language="java", filename=filename,
        functions=functions, classes=classes,
        imports=imports,
        total_lines=len(code.splitlines()),
        parse_success=True,
    )


# ──────────────────────────────────────────────────────────────────
# Public entry point
# ──────────────────────────────────────────────────────────────────

def run_parse_code(inp: dict, timeout: int = 30) -> dict:
    """Execute the code parser tool. Returns serialisable dict."""
    start = time.time()
    try:
        req = ParseCodeInput(**inp)
        lang = req.language.lower()

        # Deep cleanup: LLMs often return code wrapped in markdown blocks
        clean_code = req.code.strip()
        if clean_code.startswith("```"):
            lines = clean_code.splitlines()
            if len(lines) > 2 and lines[0].startswith("```") and lines[-1].startswith("```"):
                # Strip first and last line (```lang and ```)
                clean_code = "\n".join(lines[1:-1])

        if lang == "python":
            result = _parse_python(clean_code, req.filename)
        elif lang == "javascript":
            result = _parse_javascript(req.code, req.filename)
        elif lang == "java":
            result = _parse_java(req.code, req.filename)
        else:
            result = ParseCodeOutput(
                language=lang, filename=req.filename,
                parse_success=False,
                error_message=f"Unsupported language: {lang}"
            )
    except Exception as e:
        result = ParseCodeOutput(
            language=inp.get("language", "unknown"),
            filename=inp.get("filename", "unknown"),
            parse_success=False,
            error_message=str(e),
        )

    duration = (time.time() - start) * 1000
    return {"result": result.model_dump(), "duration_ms": round(duration, 2)}

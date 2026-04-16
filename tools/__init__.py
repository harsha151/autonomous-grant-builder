from .code_parser import run_parse_code, TOOL_SCHEMA as PARSE_SCHEMA
from .doc_generator import run_generate_documentation, TOOL_SCHEMA as DOC_SCHEMA

TOOL_SCHEMAS = [PARSE_SCHEMA, DOC_SCHEMA]

TOOL_ALLOWLIST = {"parse_code", "generate_documentation"}

TOOL_REGISTRY = {
    "parse_code": run_parse_code,
    "generate_documentation": run_generate_documentation,
}

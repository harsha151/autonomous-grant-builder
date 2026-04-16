# Evaluation Report
Generated: 2026-03-08T14:47:41.835218

## Baseline Results (Direct Tool Pipeline)

| Scenario | Parse OK | Functions | Classes | Coverage | Duration |
|----------|----------|-----------|---------|----------|----------|
| python_simple_functions | ✅ | 4 | 0 | 100.0% | 1.0ms |
| python_class_with_methods | ✅ | 0 | 1 | 80.0% | 1.0ms |
| python_no_docstrings | ✅ | 4 | 0 | 0.0% | 1.0ms |
| python_async_functions | ✅ | 3 | 0 | 100.0% | 1.0ms |
| javascript_functions | ✅ | 4 | 0 | 0.0% | 1.02ms |
| javascript_class | ✅ | 0 | 1 | 100.0% | 0.0ms |
| python_complex_class | ✅ | 0 | 2 | 100.0% | 0.98ms |
| python_syntax_error | ❌ | 0 | 0 | 100.0% | 0.0ms |
| python_empty_file | ✅ | 0 | 0 | 100.0% | 0.0ms |
| python_multiclass_module | ✅ | 0 | 3 | 100.0% | 0.0ms |

## Summary
- **Baseline parse success rate:** 9/10 (90%)
- **Scenarios run:** 10
- **Error scenarios handled:** 1
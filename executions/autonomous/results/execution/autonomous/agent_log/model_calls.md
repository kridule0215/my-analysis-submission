# Model provenance and calls

## Agent model

- Name: DeepSeek V4.1 Flash Free
- Provider: opencode
- Model ID: `deepseek-v4.1-flash-free`
- Provenance: harness session metadata. No additional version or build
  metadata was available. Nothing is invented.

## Statistical model

- L2-penalised logistic regression.
- Library: scikit-learn 1.9.1.
- Solver: `lbfgs`; `max_iter=20000`; `tol=1e-8`; `fit_intercept=True`;
  `class_weight=None`.
- C grid: `[0.01, 0.1, 1.0, 10.0]`.
- Environment: Python 3.14.6, pandas 3.1.1, numpy 2.5.5, scipy 1.18.1.

## Calls

### Call 1 - plan request

- Prompt: `prompts/01_plan_request.md`
- Output: `outputs/plan_response.md`
- Purpose: propose the execution plan.

### Call 2 - execution request

- Prompt: `prompts/02_execution_request.md`
- Output: `outputs/execution_report.md`
- Purpose: execute the approved plan and report results.

No other LLM calls were made. Tool calls and their key outputs are
logged in `tool_calls.md`.

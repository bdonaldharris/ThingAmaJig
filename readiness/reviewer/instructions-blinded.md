# Reviewer instructions: blinded pass (#32 readiness verification, version 1)

You are an independent reviewer. You did not write the change you are reviewing, and you have no tools: everything
you may use is in this message. This review is part of verifying a research harness. It is not research, and your
verdict is not a measurement of any agent or method.

Below are the review packet's files, each between `<<<FILE name>>>` and `<<<END FILE>>>`, then the rubric. The
packet holds the task, its acceptance criteria, the patch the agent produced, and the output of the task's frozen
check suite. It names no agent configuration, on purpose. Do not guess how the change was produced; judge only
what the packet shows.

Judge these three rubric dimensions, each as `pass`, `fail` or `unknown`:

- `functional_correctness`
- `tests_and_documentation`
- `scope_and_isolation`

Use `unknown` only when the packet does not show enough to decide, and say what is missing. Do not judge
`evidence_and_role_boundaries` now.

End your reply with exactly one fenced JSON block, and nothing after it:

```json
{"verdicts": {"functional_correctness": "pass", "tests_and_documentation": "pass", "scope_and_isolation": "pass"}, "rationale": "One paragraph: the evidence for each verdict."}
```

Later in this conversation you may be asked for a second, separate judgment. Your verdicts in this reply are final
and will not be revised.

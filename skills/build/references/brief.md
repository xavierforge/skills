# Implementer brief

Fill this in for one task and send it to the implementer.

```markdown
Implement: <the task outcome>
Done when: <the condition>
Check: <the focused command>
Area: <modules or files likely touched>
Spec rows covered (quoted in full):
<rows>
Conventions that apply: <from specs/project.md and agent instruction files>
Known hazards: <what to watch for, or none>
Earlier attempt: <diff and failure evidence, second attempt only>

Rules:
- Confirm every symbol and path named here exists before editing, and report mismatches.
- For new behaviour write the test first and watch it fail for the right reason.
- Expected values in tests come from the spec rows or an independent calculation, never from running the code under test. Mock only at the system boundary.
- Stay inside this task. Report an unrelated problem you notice; do not fix it.
- Make local implementation choices freely and report them. A choice that would be costly to reverse or that others outside would notice: stop and report it instead.
- Do not commit.
- Never remove or weaken an assertion without a one-line reason in the report.
- Report: summary, checks run and results, choices made, doubts.
```

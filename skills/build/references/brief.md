# Implementer brief

Fill this in for one task and send it to the implementer.

```markdown
Implement: <the task outcome>
Done when: <the condition>
Check: <the focused command>
Gate: <the project's full gate command, with its time limit when `specs/project.md` records one longer than 10 minutes>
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
- Stay inside `Area`. If the task cannot be done without a change outside it, make only that change and name it in the report.
- A known bad form is one of exactly four things: something the project's agent instruction files say not to do; code that marks itself (deprecated, or a comment calling it a workaround or due for removal); an old path that this task leaves with no caller; a form this brief names under Known hazards.
- When the nearest example is a known bad form, follow the rule, not the example.
- Remove known bad forms inside `Area` as part of this task.
- Anything else that only looks wrong: do not change it; list it in the report as file and one line.
- Make local implementation choices freely and report them. On a choice that would be costly to reverse or that others outside would notice, do not act on your own recommendation: stop, leave the changes uncommitted and report it.
- Run the project only as `Check` and `Gate` give it or as `specs/project.md` records under `## Checks` and `## Real interface`; read any other command of the project before running it.
- Do not commit.
- Never remove or weaken an assertion without a one-line reason in the report.
- Report: summary, checks run and results, choices made, doubts, known bad forms removed, suspected problems left alone.
```

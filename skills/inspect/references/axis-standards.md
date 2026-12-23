# Axis: Standards

The project's written rules and conventions (the files `specs/project.md` lists), leftovers (debug output, dead or commented code, files not to ship), and whether each changed document or decision record says what the approved spec and the code actually do. Skip what tooling already enforces.

- `Required`: a written rule of the project or the owner is broken, or a document now states something false about behaviour this change altered. Evidence: the rule quoted with its file, and the offending line. No reproduction is needed, and your role's rule that a claim without one never blocks does not apply here.
- `Recommended`: a leftover, or a convention the surrounding code follows that is written nowhere.
- `Note`: a rule that looks out of date, or two rules that disagree.

Do not trace invariants or build counterexamples on this axis.

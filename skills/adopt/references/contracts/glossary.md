# `specs/glossary.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the project's domain language, so every agent uses the user's terms in the user's meaning. Writers: `design`, `specify`, any skill the moment a term's meaning is settled. Readers: every skill.
```markdown
# Glossary
## <group, optional>

**<Term>**:
<one or two sentences: what it is>
_Avoid_: <rejected synonyms>
_Not to be confused with_: **<Term>** <optional, one clause>
```
Example:
```markdown
**Attempt**:
One upstream call the router makes while serving a **Request**; a retry or a fallback adds an attempt.
_Avoid_: try, hop
_Not to be confused with_: **Request**, which may span several attempts

**Dropped parameter**:
A parameter the router removes because the upstream does not support it, and reports to the caller.
_Not to be confused with_: **Rejected parameter**, which fails the request with 400
```
Rules: domain concepts only, no implementation detail or general programming terms. Bold other glossary terms inside definitions. Write a term when its meaning is settled, not at the end. A new term is defined here before it appears in any decision, handoff or report.

---
name: tour
description: On request, walks the owner through one area of the code as it is today by tracing a real example through it, explaining why it is shaped that way, pointing at the tests that protect it and showing where a change would go; use when the owner wants to understand a part of the codebase or a change that just shipped.
disable-model-invocation: true
---

# /tour: understand one area of the code

The owner asks an agent to point at the code instead of reading documents. This is that, done well. Nothing is written to disk: the conversation is the product.

If it is not clear what the owner wants to understand (an area, a feature, a change that just shipped), ask in one question.

## 1. Trace one real example

Pick one concrete input and follow it through today's code, in the order it travels.

Give each step as `file:line`, found by `Explore` (the read-only lookup role) and opened before it is cited. Say at each step what is decided there and on what. A step that cannot be confirmed is marked `(not confirmed)`, never guessed.

## 2. Why it is this way

For each non obvious choice, give the reason from the commit that introduced it, its pull request (through the forge's command line tool when available), a decision record listed in `specs/project.md`, or the spec of the change that shaped it under `specs/archive/`.

If no reason can be found, say so. Never invent one.

## 3. What protects it

Name the tests that would fail if this behaviour broke, after reading them. Name any gap where nothing would fail.

## 4. Where a change would go

For the kind of change the owner has in mind, name the one or two places to touch and what else would have to move with them. Ask what change they have in mind if they have not said.

## Pace

Stop after each part and let the owner steer; continue where they point. Keep each part short, with no quiz and no summary of what was just said. Show the path and let the owner probe it.

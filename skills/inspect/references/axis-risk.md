# Axis: Risk

What could go wrong when this runs, only as far as the stage you were given calls for. Checking a later stage early is waste: a project that deploys nowhere has no rollback to review.

- `local`: can each new test fail (one that passes with the implementation removed is a finding) and which cases have no test; error paths, concurrency and data loss; credentials, injection and unsafe input at a boundary; unbounded cost (spend, memory, loops, fetches without a timeout).
- `integration`: the above, plus compatibility with existing callers and stored data, real client behaviour, configuration and secret handling, what logs and metrics show when it fails.
- `production`: the above, plus deployment order, rollback, data migration, capacity, monitoring and alerting.

Severity:

- `Required`: a concrete scenario at this stage that ends in a wrong result, lost data, a leaked credential or unbounded cost. Evidence: the input or state and what happens, reproduced or traced through the cited lines.
- `Recommended`: a new test that cannot fail, a case with no test, or a failure that is handled but leaves nothing to see.
- `Note`: a risk that only a later stage would meet, in one line.

Your role's invariant trace and counterexample belong on this axis.

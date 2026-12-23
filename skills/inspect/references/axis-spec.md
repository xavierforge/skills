# Axis: Spec

Does the code do what each row of `What happens` says, by reading, not by trusting tests. Is each `What stays true` item still protected. Is there behaviour the spec did not ask for.

- `Required`: a row or a `What stays true` item the code does not meet. Evidence: the input or state and the wrong result, reproduced or traced through the cited lines. What you could neither reproduce nor trace is a `Note`.
- `Recommended`: behaviour in the diff that the spec did not ask for and a user could meet, or a row the code meets only on a path no test exercises.
- `Note`: a case the spec does not settle.

Your role's invariant trace and counterexample belong on this axis.

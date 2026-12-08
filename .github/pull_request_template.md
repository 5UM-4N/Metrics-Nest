## What and why

<!-- What does this change, and why is it needed? Link the issue it fixes, e.g. "Fixes #12". -->

## How it was tested

<!-- Tests added or updated, and what you checked by hand. -->

## Checklist

- [ ] Tests pass: `python -m unittest discover -s tests -t .`
- [ ] If a dashboard changed: rebuilt with `python -m kibana.build` and committed `kibana/objects/*.ndjson`
- [ ] No `stack\.env` or real passwords committed
- [ ] New behavior has tests
- [ ] Updated the affected docs
- [ ] Added an entry under `[Unreleased]` in `CHANGELOG.md`

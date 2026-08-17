# Contributing

Read `AGENTS.md` before changing the repository. Create focused branches and
small commits using an imperative subject (for example, `Add stale job
recovery`). Never commit secrets, `.env`, logs, or production output.

All changes must include appropriate tests and documentation. Before opening a
review, run:

```bash
pytest
python -m compileall app worker transports database models
```

Reviews should verify database migration safety, credential boundaries,
failure recovery, audit preservation, and backward compatibility. Do not
commit, tag, or push on behalf of another contributor without approval.

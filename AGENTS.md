# Repository guidance

- Keep AI findings and observed facts separate. A detected object is not a damage conclusion.
- Never fabricate coordinates, incident statistics, model accuracy or emergency information. Label synthetic development data as such.
- Keep emergency alert creation, approval and publication separate. Only an authorized admin may approve and publish.
- Validate uploaded files, size limits and paths on the server. Keep uploaded files outside the public frontend directory.
- Store location provenance (GPS metadata, user-entered approximate, simulated, or unavailable) alongside every location.
- Use typed API contracts and modular services. Keep deterministic analysis possible without an external LLM.
- Update `PROJECT_STATUS.md`, `TASKS.md` and `TESTING.md` as phases progress.
- Run relevant checks after implementation changes and record the exact command and outcome. Do not claim a check or deployment that was not run.

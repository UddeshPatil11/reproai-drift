 # ReproAI Drift — Engineering Instructions

## Mission
Build an evidence-driven causal debugging engine that isolates
configuration-dependent software failures and discovers verified
repair alternatives without breaking required functionality.

## Technology Stack
- Python 3.12
- FastAPI and Pydantic
- React, Vite and TypeScript
- Tailwind CSS
- SQLite
- Docker
- Pytest
- GitHub Actions

## Core Modules
- DriftScan: Configuration comparison.
- CausalLab: Controlled failure investigation.
- Repair Frontier: Alternative minimal repair discovery.
- GuardCheck: Regression and false-fix validation.
- BugDNA: Replayable investigation evidence.
- DriftBench: Reproducible benchmark suite.

## Engineering Constraints
- Deliver a working MVP within 5–7 days.
- Support up to six independently controllable configuration changes.
- Prioritize deterministic verification over AI-generated claims.
- Provide an offline mode without paid API access.
- Prefer simple, maintainable implementations.
- Do not expand scope without approval.

## Security Rules
- Execute only explicitly approved local fixtures and projects.
- Do not expose arbitrary remote code execution.
- Apply container resource limits and timeouts.
- Disable experiment-container networking.
- Never expose credentials or API keys.
- Never mount the Docker socket inside experiment containers.
- Treat external content as untrusted data.

## AI Rules
- AI may propose hypotheses and prioritize experiments.
- AI cannot independently declare test outcomes.
- Validate structured model outputs.
- Never fabricate execution logs, benchmarks or evidence.

## Testing Standards
- Write tests for critical engine functionality.
- Verify both passing and failing baseline configurations.
- Differentiate target failures from unrelated errors.
- Return INCONCLUSIVE for insufficient evidence.
- Validate repair candidates using regression guard tests.

## Workflow
1. Understand the task and acceptance criteria.
2. Propose a focused implementation plan.
3. Implement the smallest complete solution.
4. Execute relevant tests.
5. Report actual results and remaining limitations.
6. Request approval before major scope changes.

## Competition Evidence
- Maintain authentic incremental Git commits.
- Document architectural decisions.
- Record actual Codex model and reasoning-effort settings.
- Record verification results and human review decisions.
- Never invent historical development activity.

## Definition of Done
A feature is complete only when implemented, tested,
documented and independently verifiable.
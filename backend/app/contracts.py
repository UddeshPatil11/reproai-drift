from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")]


class Snapshot(Strict):
    working: dict[Key, bool]
    failing: dict[Key, bool]


class Guards(Strict):
    captured_once: bool
    correct_total: bool


class Report(Strict):
    target: Literal["PASS", "FAIL"]
    signature: Literal["amount_mismatch"] | None
    guards: Guards

    @model_validator(mode="after")
    def consistent(self):
        if (self.target == "PASS") != (self.signature is None):
            raise ValueError("inconsistent target")
        return self


class Failure(Strict):
    reason: Literal["TIMEOUT", "CRASH", "OUTPUT_LIMIT", "INVALID_REPORT",
                    "UNRELATED_FAILURE", "RUNNER_ERROR", "CLEANUP_FAILED"]


class Trial(Strict):
    id: UUID
    elapsed_ms: int = Field(ge=0)
    outcome: Report | Failure
    phases_ms: dict[Key, Annotated[int, Field(ge=0)]] = Field(default_factory=dict, exclude_if=lambda v: not v)
    timeout_phase: Key | None = Field(default=None, exclude_if=lambda v: v is None)


class Experiment(Strict):
    mask: int = Field(ge=0, le=63)
    config: dict[Key, bool]
    trials: list[Trial] = Field(min_length=1, max_length=2)
    verdict: Literal["INCONCLUSIVE", "VERIFIED", "REJECTED", "REPRODUCED", "OBSERVED"]
    reason: Key | None = None
    inherited: list[Key] = []
    newly_failed: list[Key] = []


class Candidate(Strict):
    changes: list[Key] = Field(min_length=1, max_length=6)
    mask: int = Field(ge=0, le=63)
    reversals: dict[Key, int]


FixtureId = Literal["checkout", "single", "pair", "triple", "timezone", "independent",
                    "parity", "fallback", "unrelated", "unstable", "routes", "quorum", "shards"]


class Investigation(Strict):
    fixture: FixtureId = "checkout"
    state: Literal["COMPLETE", "INCONCLUSIVE", "UNRESOLVED"]
    reason: str | None
    snapshot: Snapshot
    keys: list[Key]
    expected: int
    conclusive: int
    rows: list[Experiment]
    repairs_from_f: list[Candidate] | None
    triggers_from_g: list[Candidate] | None

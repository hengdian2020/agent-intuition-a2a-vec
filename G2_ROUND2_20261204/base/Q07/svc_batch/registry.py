"""稳定操作键登记（合成演练）。"""
from .models import BatchJob


class ReplayRegistry:
    def __init__(self) -> None:
        self._rows = {}

    def register(self, job: BatchJob) -> None:
        if not job.stable_op_key:
            raise ValueError("stable_op_key is required")
        if job.stable_op_key in self._rows:
            raise ValueError("stable_op_key must be unique")
        self._rows[job.stable_op_key] = {"replay_state": "open",
                                         "attempt_ordinal": job.attempt_ordinal}

    def seal(self, stable_op_key: str) -> None:
        if stable_op_key not in self._rows:
            raise ValueError("unknown stable_op_key")
        self._rows[stable_op_key]["replay_state"] = "sealed"

    def state(self, stable_op_key: str) -> dict:
        return dict(self._rows[stable_op_key])

"""核心登记表的内存实现（合成演练）。"""
from typing import Dict, List

from .models import CoreRecord


class CoreLedger:
    def __init__(self) -> None:
        self._rows: Dict[str, CoreRecord] = {}

    @staticmethod
    def _key(record: CoreRecord) -> str:
        return f"{record.tenant_scope}|{record.case_key}"

    def add(self, record: CoreRecord) -> CoreRecord:
        record.validate()
        key = self._key(record)
        if key in self._rows:
            raise ValueError("duplicate core row")
        self._rows[key] = record
        return record

    def get(self, tenant_scope: str, case_key: str) -> CoreRecord:
        return self._rows[f"{tenant_scope}|{case_key}"]

    def all_rows(self) -> List[CoreRecord]:
        return list(self._rows.values())

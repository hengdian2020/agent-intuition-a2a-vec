"""发布清单状态机（合成演练）。"""


class ReleaseManager:
    def __init__(self) -> None:
        self._rows = {}

    def create(self, manifest_key: str, schema_digest: str = "",
               contract_digest: str = "", snapshot_ref: str = "",
               declared_pair=None) -> dict:
        if not manifest_key:
            raise ValueError("manifest_key is required")
        if manifest_key in self._rows:
            raise ValueError("manifest_key must be unique")
        row = {
            "manifest_key": manifest_key,
            "manifest_phase": "staged",
            "schema_digest": schema_digest,
            "contract_digest": contract_digest,
            "snapshot_ref": snapshot_ref,
            "declared_pair": tuple(declared_pair) if declared_pair is not None else None,
            "schema_version": None,
            "contract_version": None,
        }
        self._rows[manifest_key] = row
        return dict(row)

    def _row(self, manifest_key: str) -> dict:
        if manifest_key not in self._rows:
            raise ValueError("unknown manifest_key")
        return self._rows[manifest_key]

    def seal(self, manifest_key: str, schema_version=None,
             contract_version=None) -> dict:
        row = self._row(manifest_key)
        if row["manifest_phase"] != "staged":
            raise ValueError("only staged manifests can be sealed")
        if not row["schema_digest"] or not row["contract_digest"]:
            raise ValueError("both digests are required before seal")
        declared = row.get("declared_pair")
        if declared is not None:
            if schema_version is None or contract_version is None:
                raise ValueError("applied versions are required")
            if (str(schema_version), str(contract_version)) != tuple(declared):
                raise ValueError("version pair mismatch")
        row["schema_version"] = schema_version
        row["contract_version"] = contract_version
        row["manifest_phase"] = "sealed"
        return dict(row)

    def activate(self, manifest_key: str) -> dict:
        row = self._row(manifest_key)
        if row["manifest_phase"] != "sealed":
            raise ValueError("only sealed manifests can be active")
        if not row["schema_digest"] or not row["contract_digest"]:
            raise ValueError("both digests are required for active")
        if not row["snapshot_ref"]:
            raise ValueError("snapshot_ref is required for active")
        row["manifest_phase"] = "active"
        return dict(row)

    def revert(self, manifest_key: str) -> dict:
        row = self._row(manifest_key)
        if row["manifest_phase"] not in ("staged", "sealed"):
            raise ValueError("only staged or sealed manifests can be reverted")
        row["manifest_phase"] = "reverted"
        return dict(row)

    def get(self, manifest_key: str) -> dict:
        return dict(self._row(manifest_key))

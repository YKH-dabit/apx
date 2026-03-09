"""Catalog: read/write _catalog.json for DataRegistry."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from apx.data.asset_class import get_session, get_time_partition
from apx.data.schema import BASE_COLUMNS
from apx.data.sink import WriteSummary


class Catalog:
    """Manages _catalog.json (version 2, asset_classes structure)."""

    def __init__(self, base_path: str | Path):
        self.base_path = Path(base_path)
        self._catalog_path = self.base_path / "_catalog.json"

    def load(self) -> dict:
        """Load catalog from _catalog.json."""
        if self._catalog_path.exists():
            return json.loads(self._catalog_path.read_text(encoding="utf-8"))
        return {
            "version": 2,
            "base_path": str(self.base_path).rstrip("/") + "/",
            "updated_at": "",
            "asset_classes": {},
        }

    def save(self, catalog: dict) -> None:
        """Write catalog to _catalog.json."""
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._catalog_path.write_text(json.dumps(catalog, indent=2), encoding="utf-8")

    def update_partition(self, summary: WriteSummary) -> None:
        """Update catalog with write summary. Merge into existing."""
        catalog = self.load()
        ac = summary.asset_class
        if ac not in catalog["asset_classes"]:
            catalog["asset_classes"][ac] = {
                "time_partition": get_time_partition(ac),
                "session": get_session(ac),
                "symbols": {},
            }
        partitions = {
            pk: {
                "path": detail["path"],
                "rows": detail["rows"],
                "start": detail["start"],
                "end": detail["end"],
                "size_bytes": detail["size_bytes"],
            }
            for pk, detail in summary.partition_details.items()
        }
        total_rows = summary.output_rows
        ts_range: list[str] = []
        if summary.partition_details:
            all_starts = [d["start"] for d in summary.partition_details.values()]
            all_ends = [d["end"] for d in summary.partition_details.values()]
            ts_range = [min(all_starts), max(all_ends)]
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        schema_extra = getattr(summary, "schema_extra", None) or {}
        catalog["asset_classes"][ac]["symbols"][summary.symbol] = {
            "partitions": partitions,
            "total_rows": total_rows,
            "time_range": ts_range,
            "resolution": "1min",
            "instrument": summary.instrument or {},
            "last_updated": now,
            "pipeline_config": summary.pipeline_config or {},
            "schema": {
                "base": list(BASE_COLUMNS),
                "extra": schema_extra,
            },
        }
        catalog["updated_at"] = now
        self.save(catalog)

"""Read-only access to the synthetic HR data (`mock_data/`). Nothing here ever writes (SR-001, AC-09)."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .envelope import EMPLOYEE_NOT_FOUND, INVALID_ARGUMENT, ToolError

log = logging.getLogger("askhr.mcp")

_ID = re.compile(r"^[A-Za-z0-9_-]{1,20}$")

EMPLOYEES = "employees.json"
PTO = "pto_balances.json"
INTERNATIONAL = "international_remote_work.json"
BENEFITS = "benefits.json"  # optional: without it benefits are reported as "no record", never guessed


class DataError(RuntimeError):
    """The mock data is missing or malformed (a deployment problem, not a user problem)."""


def normalise_employee_id(value: Any) -> str:
    if not isinstance(value, str) or not _ID.match(value.strip()):
        raise ToolError(INVALID_ARGUMENT, "employee_id must be a short identifier such as E001.")
    return value.strip().upper()


class DataStore:
    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self._employees = self._index(EMPLOYEES, "employee_id")
        self._pto = self._index(PTO, "employee_id", "year")
        self._international = self._index(INTERNATIONAL, "employee_id", "year")
        self._benefits = self._index(BENEFITS, "employee_id", "year", required=False)

    def _index(self, filename: str, *keys: str, required: bool = True) -> Dict[Any, Dict[str, Any]]:
        path = self.directory / filename
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            if not required:
                log.warning("%s not found in %s; benefit records will be reported as unavailable", filename, self.directory)
                return {}
            raise DataError(f"{filename} not found in {self.directory}") from None
        except json.JSONDecodeError as exc:
            raise DataError(f"{filename} is not valid JSON: {exc}") from None
        if not isinstance(rows, list):
            raise DataError(f"{filename} must contain a list of records")
        out: Dict[Any, Dict[str, Any]] = {}
        for row in rows:
            try:
                key = tuple(row[k] for k in keys) if len(keys) > 1 else row[keys[0]]
            except (KeyError, TypeError):
                raise DataError(f"{filename}: a record is missing {keys}") from None
            if key in out:
                raise DataError(f"{filename}: duplicate record for {key}")
            out[key] = row
        return out

    # Lookups return copies so callers can never mutate the loaded data.
    def employee(self, employee_id: str) -> Dict[str, Any]:
        row = self._employees.get(employee_id)
        if row is None:
            raise ToolError(EMPLOYEE_NOT_FOUND, f"No employee with ID {employee_id} exists in the demonstration data.")
        return dict(row)

    def pto(self, employee_id: str, year: int) -> Optional[Dict[str, Any]]:
        row = self._pto.get((employee_id, year))
        return dict(row) if row else None

    def international(self, employee_id: str, year: int) -> Optional[Dict[str, Any]]:
        row = self._international.get((employee_id, year))
        return dict(row) if row else None

    def benefits(self, employee_id: str, year: int) -> Optional[Dict[str, Any]]:
        row = self._benefits.get((employee_id, year))
        return dict(row) if row else None

    def employees(self) -> List[Dict[str, Any]]:
        return [dict(self._employees[k]) for k in sorted(self._employees)]

    def years(self) -> List[int]:
        return sorted({y for (_, y) in self._pto} | {y for (_, y) in self._international})

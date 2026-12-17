"""Turns the export data (accounts/export.py) into an Excel file, one sheet per kind of data.

Same rules as the JSON export: the user's own rows only, no secrets. Two Excel-specific
points: text starting with "=" must stay text (or Excel would run it as a formula), and
control characters must be removed (openpyxl refuses to write them).
"""

from datetime import UTC, datetime
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

MEDICATION_COLUMNS = [
    "id",
    "name",
    "dosage",
    "instructions",
    "pills_remaining",
    "refill_threshold",
    "active",
    "created_at",
]
SCHEDULE_COLUMNS = [
    "id",
    "medication_id",
    "medication",
    "time_of_day",
    "days_of_week",
    "start_date",
    "end_date",
    "pills_per_dose",
    "active",
]
DOSE_LOG_COLUMNS = [
    "id",
    "medication_id",
    "medication",
    "schedule_id",
    "scheduled_for",
    "status",
    "logged_at",
    "note",
    "pills_used",
]
APPOINTMENT_COLUMNS = [
    "id",
    "title",
    "type",
    "provider_name",
    "location",
    "starts_at",
    "duration_minutes",
    "preparation",
    "notes",
    "status",
]
CARE_LINK_COLUMNS = [
    "role",
    "person",
    "permission",
    "status",
    "share_medications",
    "share_appointments",
    "share_lab_results",
    "share_measurements",
    "created_at",
]

UPLOAD_COLUMNS = ["id", "kind", "original_name", "content_type", "size", "created_at"]


def _plain(value: Any) -> Any:
    """A value Excel can store: UTC text for times, comma lists, no control characters."""
    if isinstance(value, datetime):
        return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    if isinstance(value, str):
        return ILLEGAL_CHARACTERS_RE.sub("", value)
    return value


def _sheet(wb: Workbook, title: str, headers: list[str], rows: list[list[Any]]) -> None:
    ws = wb.create_sheet(title)
    widths = [len(header) for header in headers]
    for col, header in enumerate(headers, start=1):
        ws.cell(row=1, column=col, value=header).font = Font(bold=True)
    for r, row in enumerate(rows, start=2):
        for col, raw in enumerate(row, start=1):
            value = _plain(raw)
            cell = ws.cell(row=r, column=col, value=value)
            if isinstance(value, str):
                cell.data_type = "s"  # always text, even when it starts with "="
            widths[col - 1] = max(widths[col - 1], len(str(value)) if value is not None else 0)
    for col, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = min(width, 60) + 2
    ws.freeze_panes = "A2"  # keep the header visible while scrolling


def build_workbook(data: dict[str, Any]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)  # drop the empty default sheet
    medications = data["medications"]
    names = {m["id"]: m["name"] for m in medications}

    _sheet(
        wb,
        "Profile",
        ["field", "value"],
        [["exported_at", data["exported_at"]]] + [[k, v] for k, v in data["profile"].items()],
    )
    _sheet(
        wb,
        "Settings",
        ["field", "value"],
        [[k, v] for k, v in data["notification_settings"].items()],
    )
    _sheet(
        wb,
        "Medications",
        MEDICATION_COLUMNS,
        [[m[c] for c in MEDICATION_COLUMNS] for m in medications],
    )
    _sheet(
        wb,
        "Schedules",
        SCHEDULE_COLUMNS,
        [
            [
                s["id"],
                m["id"],
                m["name"],
                s["time_of_day"],
                s["days_of_week"],
                s["start_date"],
                s["end_date"],
                s["pills_per_dose"],
                s["active"],
            ]
            for m in medications
            for s in m["schedules"]
        ],
    )
    _sheet(
        wb,
        "Dose logs",
        DOSE_LOG_COLUMNS,
        [
            [
                log["id"],
                log["medication"],
                names.get(log["medication"], ""),
                log["schedule"],
                log["scheduled_for"],
                log["status"],
                log["logged_at"],
                log["note"],
                log["pills_used"],
            ]
            for log in data["dose_logs"]
        ],
    )
    _sheet(
        wb,
        "Appointments",
        APPOINTMENT_COLUMNS,
        [[a[c] for c in APPOINTMENT_COLUMNS] for a in data["appointments"]],
    )
    _sheet(
        wb,
        "Care links",
        CARE_LINK_COLUMNS,
        [[link[c] for c in CARE_LINK_COLUMNS] for link in data["care_links"]],
    )

    _sheet(
        wb,
        "Uploads",
        UPLOAD_COLUMNS,
        [[u[c] for c in UPLOAD_COLUMNS] for u in data["uploads"]],
    )

    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()

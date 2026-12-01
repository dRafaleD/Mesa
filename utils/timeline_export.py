"""Shared encoders for a filtered sequence of case timeline events."""

import csv
import json
from io import StringIO

from utils.finding_reviews import safe_csv_cell


CSV_FIELDS = ("time", "time_kind", "kind", "target", "title", "url",
              "source_url", "source_kind", "publisher_url", "checked_at")


def timeline_csv(events: list[dict]) -> str:
    output = StringIO(newline="")
    # Quote cells that contain carriage returns, even with LF record separators.
    writer = csv.writer(output, lineterminator="\n", quoting=csv.QUOTE_ALL)
    writer.writerow(CSV_FIELDS)
    for event in events:
        writer.writerow([safe_csv_cell(event.get(field, "")) for field in CSV_FIELDS])
    return output.getvalue()


def timeline_json(events: list[dict]) -> str:
    return json.dumps({"schema_version": 1, "type": "mesa_case_timeline", "events": events}, indent=2) + "\n"

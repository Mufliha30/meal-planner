"""Strategy: interchangeable meal export formats."""

import csv
import io
import json
from abc import ABC, abstractmethod

from mealplanner.memento import MEAL_FIELDS


class ExportStrategy(ABC):
    @abstractmethod
    def export(self, day, meals):
        """Return serialized meal data."""


class JsonExport(ExportStrategy):
    def export(self, day, meals):
        return json.dumps({"day": day, "meals": meals}, indent=2, allow_nan=False)


class CsvExport(ExportStrategy):
    def export(self, day, meals):
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=("day", "id", *MEAL_FIELDS))
        writer.writeheader()
        for meal in meals:
            row = dict(day=day, **meal)
            if row["name"].lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
                row["name"] = "'" + row["name"]
            if "photos" in row:
                row["photos"] = json.dumps(row["photos"])
            writer.writerow(row)
        return output.getvalue()

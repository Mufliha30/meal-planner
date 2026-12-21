"""Simulated AI vision service (Phase 1 allows modular image recognition simulation)."""


class FakeVisionService:
    """Returns canned food suggestions for an uploaded photo."""

    def analyze(self, image_name: str) -> list[dict]:
        if not image_name:
            raise ValueError("No image provided.")
        return [{"name": "Grilled chicken", "calories": 280, "portion": 1.0,
                 "sodium_mg": 420, "potassium_mg": 350, "phosphorus_mg": 220},
                {"name": "White rice", "calories": 200, "portion": 1.0,
                 "sodium_mg": 5, "potassium_mg": 55, "phosphorus_mg": 68}]

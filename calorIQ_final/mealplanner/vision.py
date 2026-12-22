"""Simulated AI vision service (Phase 1 allows modular image recognition simulation)."""

import base64
import binascii
import json
import os
import urllib.error
import urllib.request

from mealplanner.memento import MEAL_FIELDS, MealEntry


class FakeVisionService:
    """Returns canned food suggestions for an uploaded photo."""

    def analyze(self, image_name: str) -> list[dict]:
        if not image_name:
            raise ValueError("No image provided.")
        return [
            {
                "name": "Grilled chicken",
                "calories": 280,
                "portion": 1.0,
                "sodium_mg": 420,
                "potassium_mg": 350,
                "phosphorus_mg": 220,
                "protein": 43,
                "carbs": 0,
                "fat": 11,
            },
            {
                "name": "White rice",
                "calories": 200,
                "portion": 1.0,
                "sodium_mg": 5,
                "potassium_mg": 55,
                "phosphorus_mg": 68,
                "protein": 4,
                "carbs": 45,
                "fat": 0.5,
            },
        ]


class VisionService:
    """External recognition and barcode lookup; no secrets stored on disk."""

    @staticmethod
    def validate_photo(image):
        if not isinstance(image, str) or not image.startswith("data:image/"):
            raise ValueError("Choose a valid JPEG, PNG or WebP meal photo.")
        try:
            header, encoded = image.split(",", 1)
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("Photo upload failed: invalid image data.") from exc
        if len(raw) > 7_000_000:
            raise ValueError("Choose an image under 7 MB.")
        valid = (
            header == "data:image/jpeg;base64"
            and raw.startswith(b"\xff\xd8\xff")
            or header == "data:image/png;base64"
            and raw.startswith(b"\x89PNG\r\n\x1a\n")
            or header == "data:image/webp;base64"
            and raw[:4] == b"RIFF"
            and raw[8:12] == b"WEBP"
        )
        if not valid:
            raise ValueError("Photo upload failed: unsupported or invalid image.")

    @staticmethod
    def _request(req, timeout):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise ValueError(
                    "Recognition quota or rate limit reached. Check API billing or try again later."
                ) from exc
            if exc.code in (401, 403):
                raise ValueError(
                    "External service denied access. Check your API credentials."
                ) from exc
            if exc.code == 404:
                raise ValueError("Product or recognition service not found.") from exc
            raise ValueError(
                "External service temporarily unavailable. Try again later."
            ) from exc
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise ValueError(
                "Could not contact the external service. Try again later."
            ) from exc

    def scan(self, image, simulated=False):
        if simulated:
            if image:
                self.validate_photo(image)
            foods = FakeVisionService().analyze("demo.jpg")
            return foods
        self.validate_photo(image)
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise ValueError(
                "Real recognition is unavailable: configure OPENAI_API_KEY or use Demo scan."
            )
        payload = {
            "model": os.environ.get("VISION_MODEL", "gpt-4.1-mini"),
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Identify visible foods. Return JSON with foods array (empty if none). Each food must include name, calories, portion, protein, carbs, fat, sodium_mg, potassium_mg, phosphorus_mg. Values are estimates for the pictured serving, macros in grams, minerals in mg. No medical or dietary advice.",
                        },
                        {"type": "image_url", "image_url": {"url": image}},
                    ],
                }
            ],
            "response_format": {"type": "json_object"},
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            json.dumps(payload).encode(),
            {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        )
        result = self._request(req, 60)
        try:
            return self._parse_foods(result["choices"][0]["message"]["content"])
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(
                "Recognition returned invalid results. Try another photo or log manually."
            ) from exc

    @staticmethod
    def _parse_foods(content):
        try:
            foods = json.loads(content)["foods"]
            if not isinstance(foods, list):
                raise TypeError
            validated = [
                {
                    k: v
                    for k, v in MealEntry(
                        **{
                            k: v
                            for k, v in f.items()
                            if k in MEAL_FIELDS and k != "photos"
                        }
                    )
                    .as_dict()
                    .items()
                    if k != "photos"
                }
                for f in foods
            ]
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
            raise ValueError(
                "Recognition returned invalid results. Try another photo or log manually."
            ) from exc
        if not validated:
            raise ValueError(
                "No food detected. Try a clearer meal photo or log manually."
            )
        return validated

    def _local_chat(self, prompt, image=None):
        message = {"role": "user", "content": prompt}
        if image:
            message["images"] = [image.split(",", 1)[1]]
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/chat",
            json.dumps(
                {
                    "model": os.environ.get("OLLAMA_VISION_MODEL", "gemma3:4b"),
                    "messages": [message],
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0.2, "num_ctx": 4096},
                }
            ).encode(),
            {"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                result = json.load(response)
            return result["message"]["content"]
        except (
            urllib.error.URLError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
        ) as exc:
            raise ValueError(
                "Local AI unavailable or timed out. Start Ollama and run ollama pull gemma3:4b, then retry or use Demo scan."
            ) from exc

    def local_scan(self, image):
        self.validate_photo(image)
        content = self._local_chat(
            "Identify visible foods in this image. Return JSON object with foods array; empty if no food. Each food has name, calories, portion, protein, carbs, fat, sodium_mg, potassium_mg, phosphorus_mg, finite nonnegative estimated amounts for the pictured serving. Macros grams, minerals mg. No medical advice.",
            image,
        )
        return self._parse_foods(content)

    def rank_recipes(self, candidates, prefs):
        content = self._local_chat(
            "Rank these recipe IDs by the stated cuisine and preparation preferences, do not invent recipes or give medical advice. Return JSON object with ranked array of IDs. Preferences: "
            + json.dumps(prefs)
            + ". Candidates: "
            + json.dumps(candidates)
        )
        try:
            ids = json.loads(content)["ranked"]
            allowed = {r["id"] for r in candidates}
            if (
                not isinstance(ids, list)
                or not ids
                or any(not isinstance(i, str) or i not in allowed for i in ids)
            ):
                raise ValueError
            return ids
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                "Local AI returned an invalid plan. Use Personalized plan instead."
            ) from exc

    def barcode(self, code):
        if (
            not isinstance(code, str)
            or not code.isascii()
            or not code.isdigit()
            or not 8 <= len(code) <= 14
        ):
            raise ValueError("Enter an 8–14 digit barcode.")
        if code == "012345678905":
            return [
                {
                    "name": "Demo granola (sample barcode)",
                    "portion": 1,
                    "calories": 180,
                    "protein": 4,
                    "carbs": 30,
                    "fat": 5,
                    "sodium_mg": 100,
                }
            ]
        req = urllib.request.Request(
            "https://world.openfoodfacts.org/api/v2/product/" + code + ".json",
            headers={"User-Agent": "CalorIQClassroom/2.0"},
        )
        product = self._request(req, 15).get("product")
        if not product:
            raise ValueError("Product not found. Log it manually.")
        n = product.get("nutriments", {})
        return [
            dict(
                name=product.get("product_name") or "Packaged food",
                portion=1,
                calories=n.get("energy-kcal_100g", 0),
                protein=n.get("proteins_100g", 0),
                carbs=n.get("carbohydrates_100g", 0),
                fat=n.get("fat_100g", 0),
                sodium_mg=1000 * n.get("sodium_100g", 0),
            )
        ]

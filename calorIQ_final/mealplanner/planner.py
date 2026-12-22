"""Account-specific meal ideas and grocery lists; no medical prescriptions."""

RECIPES = [
    (
        "oats",
        "Breakfast",
        "Apple cinnamon oatmeal",
        "American",
        True,
        10,
        ["oats", "apple", "cinnamon", "milk"],
    ),
    (
        "poha",
        "Breakfast",
        "Vegetable poha",
        "Indian",
        True,
        20,
        ["flattened rice", "peas", "onion", "lemon"],
    ),
    (
        "yogurt",
        "Breakfast",
        "Yogurt and fruit bowl",
        "Mediterranean",
        True,
        10,
        ["Greek yogurt", "berries", "oats"],
    ),
    (
        "egg",
        "Breakfast",
        "Egg and rice bowl",
        "Asian",
        True,
        15,
        ["eggs", "rice", "scallions"],
    ),
    (
        "chicken",
        "Lunch",
        "Chicken and rice bowl",
        "Asian",
        False,
        25,
        ["chicken", "rice", "carrots", "scallions"],
    ),
    (
        "chana",
        "Lunch",
        "Chickpea and rice bowl",
        "Indian",
        True,
        25,
        ["chickpeas", "rice", "onion", "tomato"],
    ),
    (
        "hummus",
        "Lunch",
        "Hummus vegetable wrap",
        "Mediterranean",
        True,
        15,
        ["hummus", "tortilla", "cucumber", "lettuce"],
    ),
    (
        "sandwich",
        "Lunch",
        "Turkey and vegetable sandwich",
        "American",
        False,
        10,
        ["turkey", "bread", "lettuce", "tomato"],
    ),
    (
        "tofu",
        "Dinner",
        "Tofu vegetable stir-fry",
        "Asian",
        True,
        20,
        ["tofu", "broccoli", "carrots", "rice"],
    ),
    (
        "dal",
        "Dinner",
        "Lentil dal with rice",
        "Indian",
        True,
        30,
        ["lentils", "rice", "onion", "tomato"],
    ),
    (
        "salmon",
        "Dinner",
        "Salmon with roasted vegetables",
        "Mediterranean",
        False,
        30,
        ["salmon", "potatoes", "zucchini"],
    ),
    (
        "pasta",
        "Dinner",
        "Tomato and spinach pasta",
        "American",
        True,
        20,
        ["pasta", "tomato", "spinach"],
    ),
    (
        "toast",
        "Breakfast",
        "Avocado toast",
        "American",
        True,
        10,
        ["bread", "avocado", "lemon"],
    ),
    (
        "salad",
        "Lunch",
        "Lentil cucumber salad",
        "Mediterranean",
        True,
        10,
        ["cooked lentils", "cucumber", "lemon"],
    ),
    (
        "noodles",
        "Dinner",
        "Vegetable noodles",
        "Asian",
        True,
        15,
        ["noodles", "carrots", "cabbage"],
    ),
]


class PlannerService:
    def __init__(self, db):
        self.db = db

    def preferences(self, user):
        return self.db.get_planner_preferences(user)

    def save_preferences(self, user, data):
        cuisine, style = data.get("cuisine"), data.get("style")
        minutes = int(data.get("minutes", 30))
        if cuisine not in ("Any", "American", "Indian", "Mediterranean", "Asian"):
            raise ValueError("Choose a valid cuisine.")
        if style not in ("Any", "Vegetarian") or minutes not in (15, 30, 60):
            raise ValueError("Choose a valid food preference and preparation time.")
        self.db.set_planner_preferences(
            user, {"cuisine": cuisine, "style": style, "minutes": minutes}
        )

    def candidates(self, user):
        prefs = self.preferences(user)
        return [
            {
                "id": i,
                "slot": slot,
                "name": name,
                "cuisine": cuisine,
                "vegetarian": veg,
                "minutes": mins,
                "ingredients": ingredients,
            }
            for i, slot, name, cuisine, veg, mins, ingredients in RECIPES
            if (prefs["style"] != "Vegetarian" or veg) and mins <= prefs["minutes"]
        ]

    def suggest(self, user, day, ranked=None):
        prefs = self.preferences(user)
        candidates = self.candidates(user)
        selected = []
        for slot in ("Breakfast", "Lunch", "Dinner"):
            options = [r for r in candidates if r["slot"] == slot]
            options.sort(key=lambda r: r["cuisine"] != prefs["cuisine"])
            if ranked:
                options.sort(
                    key=lambda r: (
                        ranked.index(r["id"]) if r["id"] in ranked else len(ranked)
                    )
                )
            if options:
                if ranked:
                    selected.append(options[0])
                else:
                    preferred = [r for r in options if r["cuisine"] == prefs["cuisine"]]
                    choices = preferred or options
                    selected.append(choices[int(day[-2:]) % len(choices)])
        return selected

    def grocery(self, user):
        return self.db.get_grocery(user)

    def add_grocery(self, user, name):
        name = str(name).strip()
        if not name or len(name) > 100:
            raise ValueError("Enter an ingredient name up to 100 characters.")
        self.db.add_grocery(user, name)

    def update_grocery(self, user, name, checked):
        self.db.update_grocery(user, name, bool(checked))

    def remove_grocery(self, user, name):
        self.db.remove_grocery(user, name)

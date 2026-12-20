"""Build a one-day proposal from the currently available recipes only."""
import json
from math import fsum
from random import SystemRandom
from django.conf import settings
from django.db.models import Count, Avg, Prefetch
from django.utils.timezone import localdate
from .models import Recipe, Portion, Package

BERRIES = json.loads((settings.BASE_DIR / "data" / "berries.json").read_text(encoding="utf-8"))
APPLE_METHODS = json.loads((settings.BASE_DIR / "data" / "apples.json").read_text(encoding="utf-8"))

PROFILES = [
    ("Ребёнок 1", 1400, 1500), ("Ребёнок 2", 1400, 1500),
    ("Супруга", 1400, 1500), ("Мужчина", 2000, 2150),
]


def labels(user):
    if not user.is_authenticated:
        return {}
    return {p["ingredient_id"]: p for p in Package.objects.filter(
        user=user, ingredient__packaged=True, expires__gte=localdate()).values(
            "ingredient_id", "product", "maker", "lot", "expires", "checked", "quote", "mark", "nutrition")}


def dishes(user):
    confirmed = labels(user)
    recipes = Recipe.objects.annotate(score=Avg("rating__stars"), votes=Count("rating")).prefetch_related(
        Prefetch("portion_set", queryset=Portion.objects.select_related("ingredient")))
    def nutrient(part, j):
        spec = confirmed.get(part.ingredient_id, {}).get("nutrition") or part.ingredient.values
        return part.grams * spec[j]

    result = {}
    for meal in recipes:
        parts = list(meal.portion_set.all())
        # Use the same accurate summation on all supported Python versions before rounding.
        values = [round(fsum(nutrient(p, j) for p in parts) / 100, 2) for j in range(4)]
        missing = [p.ingredient_id for p in parts if p.ingredient.packaged and p.ingredient_id not in confirmed]
        result[meal.pk] = dict(id=meal.pk, name=meal.name, category=meal.category,
            minutes=meal.minutes, active=meal.active, kind=meal.kind, pieces=meal.pieces, steps=meal.steps, missing=missing,
            ingredients={p.ingredient_id:p.grams for p in parts}, values=values,
            rating=round(meal.score or 0, 1), votes=meal.votes)
        if str(meal.pk) in BERRIES:
            result[meal.pk]["berries"] = BERRIES[str(meal.pk)]
        if str(meal.pk) in APPLE_METHODS and "ap" in result[meal.pk]["ingredients"]:
            result[meal.pk]["microwave"] = APPLE_METHODS[str(meal.pk)]
    return result, confirmed


PROTEINS = {"sa":"fish", "co":"fish", "bf":"beef", "bm":"beef", "ve":"beef",
            "ch":"chicken", "ct":"chicken", "leg":"chicken", "tu":"turkey",
            "ra":"rabbit", "lm":"lamb"}


def variety(plan, catalog):
    """Rank plausible proposals, without making medical claims about individual targets."""
    meats, mains = [], []
    grams = [0., 0., 0.]
    for portion in plan["items"]:
        dish = catalog[portion["id"]]
        mains.append(next(iter(dish["ingredients"])))
        meats.extend(PROTEINS[k] for k in dish["ingredients"] if k in PROTEINS)
        for i in range(3):
            grams[i] += portion["size"] * dish["values"][i+1] / 4
    # Prefer variety, a plant component and moderate macro distribution.
    protein, fat, carb = (grams[i]*factor/plan["total"] for i, factor in enumerate((4,9,4)))
    repeated = len(meats) - len(set(meats))
    return (repeated * 6 + max(0,len(meats)-2) * 4 + len(mains) - len(set(mains))
            + abs(protein - .20)*12 + abs(fat - .30)*6 + abs(carb - .50)*8)


class Infeasible(ValueError):
    pass


def propose(catalog, profile, low, high, salad=False, quick=False, fixed=None):
    if fixed is not None:
        return _build(catalog,profile,low,high,salad,quick,fixed)
    candidates = []
    for _ in range(24):
        try:
            candidates.append(_build(catalog, profile, low, high, salad, quick))
        except Infeasible:
            continue
    if not candidates:
        raise ValueError("Не удалось подобрать обычные порции. Проверьте диапазон калорий.")
    # Allow a single family menu to scale up to the largest default target.
    scalable = [p for p in candidates if sum(
        catalog[v["id"]]["values"][0] / 4 * (1.8 if i<6 else .65)
        for i,v in enumerate(p["items"])) >= 2075]
    return min(scalable or candidates, key=lambda p: variety(p, catalog))


def _build(catalog, profile, low, high, salad, quick, fixed=None):
    if type(profile) != int or profile not in range(4) or any(type(x) != int for x in (low, high)) or not 1 <= low <= high <= 9999:
        raise ValueError("Укажите профиль и положительный диапазон калорий.")
    child = profile < 2
    slots = [
        ("Завтрак", ["Завтраки", "Каши"], .24),
        ("Обед", ["Супы"], .10),
        ("Обед", ["Горячее", "Гарниры"], .23),
        ("Полдник", ["Десерты", "Закуски", "Выпечка"], .10),
        ("Ужин", ["Горячее"], .24),
        ("Ужин", ["Гарниры"], .09),
    ]
    if salad:
        slots.append(("Обед", ["Салаты"], 0))
    target = (low + high) / 2
    result, used = [], set()
    rng = SystemRandom()
    if fixed is not None and (not isinstance(fixed, list) or len(fixed) != len(slots)):
        raise ValueError("Проверьте набор блюд.")
    for i, (time, categories, share) in enumerate(slots):
        options = [d for d in catalog.values() if d["category"] in categories and d["id"] not in used
                   and not d["missing"] and (not quick or d["minutes"] <= 30)
                   # Keep added yeast an occasional, deliberate choice in the snack slot.
                   and (d["id"] == fixed[i] if fixed is not None else "yeast" not in d["ingredients"])]
        if not options:
            raise ValueError("Блюдо недоступно. Проверьте упаковки или измените фильтр времени.")
        # Prefer recipes near a regular serving, varying among the best fits.
        options.sort(key=lambda d: abs(d["values"][0]/4 - target*share))
        if fixed is None and i == 2 and rng.random() < .5:
            options = [d for d in options if d["category"] == "Гарниры"] or options
        dish = rng.choice(options[:min(12, len(options))])
        used.add(dish["id"])
        kcal = dish["values"][0] / 4
        size = (.25 if child else .65) if not share else max(.45, min(1.6, target*share/kcal))
        result.append(dict(id=dish["id"], meal=time, size=round(size, 2), unit=kcal))

    def total():
        return sum(round(p["size"]*p["unit"]) for p in result)

    # Move in 1% portion increments. Salad is never increased to fill the target.
    for _ in range(600):
        diff = target - total()
        if abs(diff) <= 2:
            break
        delta = .01 if diff > 0 else -.01
        choices = [p for p in result[:6] if .35 <= p["size"] + delta <= 1.8]
        if not choices:
            break
        best = min(choices, key=lambda p: p["size"] if delta > 0 else -p["size"])
        old = best["size"]
        best["size"] = round(old + delta, 2)
        if abs(target-total()) > abs(diff):
            best["size"] = old
            break
    if not low <= total() <= high:
        raise Infeasible("В выбранный диапазон не удалось попасть с обычными порциями. Замените блюдо или расширьте диапазон.")
    for p in result:
        p["kcal"] = round(p["size"]*p.pop("unit"))
    return dict(profile=profile, low=low, high=high, quick=quick, salad=salad, total=total_kcal(result), items=result)


def total_kcal(items):
    return sum(i["kcal"] for i in items)

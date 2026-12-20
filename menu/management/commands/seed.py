import json
import re
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from menu.models import Ingredient, Recipe, Portion

# Explicit list of whole foods reviewed against the source. New items fail closed.
WHOLE = {19,20,21,22,24,35,36,37,44,45,50,51,52,53,60,62,74,79,82,85,
         90,99,108,111,114,115,117,118,127,128,129,132,134,153,158,161,
         204,209,246,414,419,472}
# Approval of a specific product never grants an exemption to the whole category.
EXEMPT = {
    "salt": (417, "Соль поваренная"),
    "sug": (459, "Сахар"),
    "pow": (462, "Сахарная пудра из сахара без добавок"),
    "crumb": (458, "Рисовые хлебцы Dr.Korner с молочным шоколадом"),
    "qe": (14, "Перепелиные яйца в скорлупе"),
    "fl": (342, "Мука универсальная без глютена Garnec"),
}
BERRIES = {"bb":(62,False), "bbf":(62,True), "ras":(64,False), "rasf":(64,True)}
LIMITED = {33,34,64}  # Flakes only. Raspberry is optional and excluded from automatic plans.
PACK = {26,27,31,33,34,281,298,285,309,312,315,324,351,431,439,458}


class Command(BaseCommand):
    help = "Загрузить проверенный каталог и при наличии сверить его с Excel"

    def add_arguments(self, parser):
        parser.add_argument("--xlsx")

    @transaction.atomic
    def handle(self, *args, **opts):
        folder = settings.BASE_DIR / "data"
        sheet = None
        if opts["xlsx"]:
            import openpyxl
            book = openpyxl.load_workbook(opts["xlsx"], data_only=True)
            sheet = book["Продукты"]
            if sheet.max_row != 508 or book["Правила семьи"].max_row != 33:
                raise CommandError("Структура файла изменилась, проверьте соответствие строк.")
        ids = set()
        for item in json.loads((folder/"ingredients.json").read_text(encoding="utf-8")):
            row = item["row"]
            key = item.pop("id")
            original = item.pop("source_name")
            allowed = row in (PACK if item["packaged"] else WHOLE)
            if key in EXEMPT:
                allowed = not item["packaged"] and EXEMPT[key] == (row,item["name"])
            if row in {62,64} or key in BERRIES:
                allowed = BERRIES.get(key) == (row, item["packaged"])
            if key in ids or not allowed:
                raise CommandError("Проверьте допуск " + key)
            if sheet:
                yes, no, caution = [c.value for c in sheet[row][3:6]]
                if no or (not yes and not (row in LIMITED and caution)) or (caution and row not in LIMITED) or sheet.cell(row,3).value != item["category"] or sheet.cell(row,2).value != original:
                    raise CommandError(f"Требуется пересмотр строки {row}")
            ids.add(key)
            Ingredient.objects.update_or_create(id=key, defaults=item)
        berries = json.loads((folder/"berries.json").read_text(encoding="utf-8"))
        lines = (folder/"meals.txt").read_text(encoding="utf-8").splitlines()
        for index, line in enumerate((l for l in lines if l and not l.startswith("#")), 1):
            category, name, times, weights, *steps = line.split("|")
            category, _, kind = category.partition("/")
            minutes, active, pieces = map(int, (times+" 0").split()[:3])
            if not (0 < active <= minutes <= 60 and active <= 20 and len(steps) >= 3):
                raise CommandError(name)
            meal, _ = Recipe.objects.update_or_create(id=index, defaults=dict(
                name=name, category=category, kind=kind, pieces=pieces, minutes=minutes, active=active, steps=steps))
            meal.portion_set.all().delete()
            parts = []
            for part in weights.split():
                match = re.fullmatch(r"([a-z]+)([1-9][0-9]*)", part)
                if not match or match[1] not in ids:
                    raise CommandError(f"{name} — {part}")
                if match[1] in {"ras","rasf"}:
                    raise CommandError("Малину можно добавлять только по выбору в карточке блюда.")
                parts.append(Portion(recipe=meal, ingredient_id=match[1], grams=int(match[2])))
            if any(part.ingredient_id == "bb" for part in parts):
                guide = berries.pop(str(index), {})
                replacements = guide.get("overrides", {})
                if (not guide.get("finish") or guide.get("raspberry", 0) <= 0 or
                        not replacements or any(not 1 <= int(i) <= len(steps) for i in replacements)):
                    raise CommandError("Проверьте варианты с ягодами для " + name)
            Portion.objects.bulk_create(parts)
        if berries:
            raise CommandError("Есть подсказки для рецептов без голубики.")
        if Recipe.objects.count() != index or Ingredient.objects.count() != len(ids):
            raise CommandError("Обнаружены старые данные. Проверьте связи перед удалением.")
        self.stdout.write(f"{index} блюд, {len(ids)} продуктов")

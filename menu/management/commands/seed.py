import json
import re
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from menu.labels import EXEMPT
from menu.models import Ingredient, Recipe, Portion

# Explicit list of whole foods reviewed against the source. New items fail closed.
WHOLE = {19,20,21,22,24,35,36,37,44,45,50,51,52,53,60,74,79,82,85,
         90,99,108,111,114,115,117,118,127,128,129,132,134,153,158,161,
         204,209,246,414,419,472}
LIMITED = {33,34,64}  # Flakes only. Raspberry is optional and excluded from automatic plans.
PACK = {31,33,34,284,285,298,302,309,312,315,324,351,431,439,458}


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
            if key in ids or not allowed:
                raise CommandError("Проверьте допуск " + key)
            if sheet:
                yes, no, caution = [c.value for c in sheet[row][3:6]]
                if no or (not yes and not (row in LIMITED and caution)) or (caution and row not in LIMITED) or sheet.cell(row,3).value != item["category"] or sheet.cell(row,2).value != original:
                    raise CommandError(f"Требуется пересмотр строки {row}")
            ids.add(key)
            Ingredient.objects.update_or_create(id=key, defaults=item)
        berries = json.loads((folder/"berries.json").read_text(encoding="utf-8"))
        apples = json.loads((folder/"apples.json").read_text(encoding="utf-8"))
        lines = (folder/"meals.txt").read_text(encoding="utf-8").splitlines()
        for index, line in enumerate((l for l in lines if l and not l.startswith("#")), 1):
            category, name, times, weights, *steps = line.split("|")
            category, _, kind = category.partition("/")
            minutes, active, pieces = map(int, (times+" 0").split()[:3])
            # Yeasted dough also needs a hands-off rise. Keep the same active time limit.
            needs_rise = any(re.fullmatch(r"yeast[1-9][0-9]*", part) for part in weights.split())
            max_minutes = 90 if category == "Выпечка" and needs_rise else 60
            if not (0 < active <= minutes <= max_minutes and active <= 20 and len(steps) >= 3):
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
            has_blueberries = any(part.ingredient_id == "bb" for part in parts)
            if has_blueberries or str(index) in berries:
                guide = berries.pop(str(index), {})
                replacements = guide.get("overrides", {})
                if (not guide.get("finish") or guide.get("raspberry", 0) <= 0 or
                        bool(replacements) != has_blueberries or
                        (not has_blueberries and not guide.get("jam")) or
                        any(not 1 <= int(i) <= len(steps) for i in replacements)):
                    raise CommandError("Проверьте варианты с ягодами для " + name)
                if "jam" in guide and (guide["jam"] <= 0 or not guide.get("jamFinish") or
                                       "jam" not in ids or any(p.ingredient_id == "jam" for p in parts)):
                    raise CommandError("Проверьте вариант с вареньем для " + name)
            method = apples.pop(str(index), None)
            if method is not None:
                if (not any(part.ingredient_id == "ap" for part in parts)
                        or not 0 < method["active"] <= method["minutes"] <= minutes
                        or method["active"] > 20 or len(method["steps"]) < 3
                        or not isinstance(method["whole"], bool)
                        or bool(method.get("frozen")) != has_blueberries
                        or any(not 1 <= int(i) <= len(method["steps"]) for i in method.get("frozen", {}))):
                    raise CommandError("Проверьте приготовление яблок в СВЧ для " + name)
            Portion.objects.bulk_create(parts)
        if apples:
            raise CommandError("Проверьте номера рецептов с яблоками для СВЧ.")
        if berries:
            raise CommandError("Проверьте номера рецептов с ягодами.")
        if Recipe.objects.count() != index or Ingredient.objects.count() != len(ids):
            raise CommandError("Обнаружены старые данные. Проверьте связи перед удалением.")
        self.stdout.write(f"{index} блюд, {len(ids)} продуктов")

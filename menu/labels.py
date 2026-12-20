"""Family exceptions and screening for products that need a verified label."""
import re

# Approval of a specific product never grants an exemption to the whole category.
EXEMPT = {
    "bb": (62, "Голубика свежая"),
    "bbf": (62, "Голубика замороженная без сахара"),
    "ras": (64, "Малина свежая"),
    "rasf": (64, "Малина замороженная без сахара"),
    "jam": (446, "Малиновое варенье"),
    "olive": (32, "Масло оливковое без добавок"),
    "salt": (417, "Соль поваренная"),
    "sug": (459, "Сахар"),
    "pow": (462, "Сахарная пудра из сахара без добавок"),
    "crumb": (458, "Рисовые хлебцы Dr.Korner с молочным шоколадом"),
    "qe": (14, "Перепелиные яйца в скорлупе"),
    "fl": (342, "Мука универсальная без глютена Garnec"),
    "milk": (26, "Молоко 3,25%"),
    "kefir": (28, "Кефир 2,5%"),
    "cream": (27, "Сливки для взбивания 35–36%"),
    "sour": (281, "Сметана 20%"),
    "tvorog": (284, "Творог 5% без добавок"),
    "curd": (285, "Творог зернёный 4%"),
    "yeast": (427, "Сухие дрожжи «Парфэ Декор» без глютена"),
}

EGG = r"(?:(?:куриных )?яиц|куриного яйца|яичного белка и желтка|яиц \(белка и желтка\))"
GLUTEN = r"глютена"
JOIN = r"(?: и |, | или | и следов |, следов | ни |, ни )"


def explicit_no_traces(quote):
    text = " ".join(quote.lower().replace("ё", "е").split()).rstrip(".!")
    pairs = rf"(?:{EGG}{JOIN}{GLUTEN}|{GLUTEN}{JOIN}{EGG})"
    def declaration(items):
        return (rf"(?:(?:продукт |продукция )?не (?:содержит|содержат) (?:даже )?следов {items}"
                rf"|(?:даже )?следов {items} нет"
                rf"|следы {items} отсутствуют|без следов {items}|отсутствуют следы {items})")
    split = r"(?:\. |, |\s*;\s*)"
    accepted = [
        declaration(pairs),
        declaration(EGG) + split + declaration(GLUTEN),
        declaration(GLUTEN) + split + declaration(EGG),
        r"(?:contains )?no traces of (?:eggs? (?:and|or) gluten|gluten (?:and|or) eggs?)",
    ]
    return any(re.fullmatch(pattern, text) for pattern in accepted)

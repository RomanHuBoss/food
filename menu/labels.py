"""Conservative text screening. A family member must also read and attest the actual label."""
import re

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

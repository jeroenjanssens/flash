# /// script
# requires-python = ">=3.10"
# dependencies = ["pyphen"]
# ///
"""Build the Staal decks (public/decks/staal-groep-5 and staal-groep-4) from their word lists
(scripts/staal/woorden.tsv and woorden-groep-4.tsv, see DECKS).

Every word is a card with its Staal category and the rule that goes with it, in the words of
Staal's regelkaart for groep 5 (Malmberg), with the word filled in where the rule has a blank
(the klankgroep, the grondwoord, the two words of a samenstelling; worked out from the word when
the list doesn't give it). New words get a card id, which is written back into the word list:
ids never change, so progress is kept.

Every word gets its blokjes and its klankgroepen (see scripts/staal/blokjes.py; words the
rules get wrong have their blokjes in the blokjes column of the word list). The numbered categories get Staal's pictogram
(copied from scripts/staal/icons/<number>.webp, cut out of the category cards by
scripts/staal/extract_icons.sh). Run `just audio public/decks/<deck>` afterwards for the
pronunciation (Piper).

Usage: uv run scripts/make_staal_deck.py [groep-5|groep-4 …]   (default: all decks)
"""

import json
import re
import secrets
import shutil
import string
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "staal"))
from blokjes import blocks as sound_blocks, notation, staal_klankgroepen  # noqa: E402

L = lambda nl, en: {"nl": nl, "en": en}  # noqa: E731
CREDITS = ("Rules from Staal's regelkaart for groep 5; pictograms from Staal's category cards "
           "(https://www.onderwijsvanmorgen.nl/wp-content/uploads/2021/04/Staal-Categoriekaarten-spelling-pictogrammen-A3.pdf).")

# The decks: their word list, folder, id (never changes), title, colour, source, and the names of
# the `list` column's values (each becomes a tag, i.e. a practice set).
DECKS = {
    "groep-5": {
        "words": "woorden.tsv",
        "folder": "staal-groep-5",
        "id": "0b6f2c43-7f53-4d0e-9a5c-6c2d0e8a7b15",
        "title": L("Staal spelling groep 5", "Staal spelling, group 5"),
        "description": L(
            "Lezen, spellen en de categorieën van Staal: de woorden van groep 5 (zomer tot kerst) en groep 4.",
            "Reading, spelling and Staal's categories (a Dutch spelling method): the words of group 5 (summer to Christmas) and group 4.",
        ),
        "color": "#22a06b",
        "source": {
            "title": "Staal spelling, regelkaart groep 4 en 5; woordenlijsten groep 4 en 5",
            "publisher": "Malmberg",
            "copyright": "Categorieën, regels en pictogrammen: © Malmberg, 's-Hertogenbosch",
            "url": "https://cbshetsterrenlicht.nl/wp-content/uploads/2020/08/Woordenlijst-Staal-spellinggroep-5.pdf",
            "notes": "Words from the groep 5 list of cbs Het Sterrenlicht (url) and the groep 4 list of bs Jan Baptist "
                     "(https://www.bsjanbaptist.nl/wp-content/uploads/2014/11/SpellingGroep4.pdf), the latter sorted into "
                     "Staal categories. " + CREDITS + " See scripts/staal/woorden.tsv.",
        },
        "lists": {
            "5": ("lijst-groep-5", L("Lijst groep 5", "List group 5")),
            "4": ("lijst-groep-4", L("Lijst groep 4", "List group 4")),
        },
    },
    "groep-4": {
        "words": "woorden-groep-4.tsv",
        "folder": "staal-groep-4",
        "id": "6f1d9c2e-4b7a-4e35-8c0d-93a5e2b71f48",
        "title": L("Staal spelling groep 4", "Staal spelling, group 4"),
        "description": L(
            "Lezen, spellen en de categorieën van Staal: de woordenlijst van groep 4.",
            "Reading, spelling and Staal's categories (a Dutch spelling method): the word list of group 4.",
        ),
        "color": "#1e9bd7",
        "source": {
            "title": "Staal spelling, woordenlijst groep 4; regelkaart groep 5",
            "publisher": "Malmberg",
            "copyright": "Woordenlijst, categorieën, regels en pictogrammen: © Malmberg, 's-Hertogenbosch",
            "notes": "Words from Staal's Woordenlijst groep 4, from photos of the booklet. " + CREDITS
                     + " See scripts/staal/woorden-groep-4.tsv.",
        },
        # The parts of the word list, as practice sets.
        "lists": {
            "hakwoord-mkm": ("hakwoord-mkm", L("Hakwoord mkm", "Hakwoord mkm")),
            "hakwoord-mmkm": ("hakwoord-mmkm", L("Hakwoord mmkm", "Hakwoord mmkm")),
            "hakwoord-mkmm": ("hakwoord-mkmm", L("Hakwoord mkmm", "Hakwoord mkmm")),
            "hakwoord-mmkmm": ("hakwoord-mmkmm", L("Hakwoord mmkmm", "Hakwoord mmkmm")),
            "hakwoord-mkmmm": ("hakwoord-mkmmm", L("Hakwoord mkmmm", "Hakwoord mkmmm")),
            "hakwoord-mmmkm": ("hakwoord-mmmkm", L("Hakwoord mmmkm", "Hakwoord mmmkm")),
            "hakwoord-mmmkmm": ("hakwoord-mmmkmm", L("Hakwoord mmmkmm", "Hakwoord mmmkmm")),
            "hakwoord-mmkmmm": ("hakwoord-mmkmmm", L("Hakwoord mmkmmm", "Hakwoord mmkmmm")),
            "hakwoord-overig": ("hakwoord-overig", L("Hakwoord overig", "Hakwoord overig")),
            "korte-klank": ("korte-klank", L("Klankgroepen: korte klank", "Klankgroepen, korte klank")),
            "lange-klank": ("lange-klank", L("Klankgroepen: lange klank", "Klankgroepen, lange klank")),
            "tweetekenklank": ("tweetekenklank", L("Klankgroepen: tweetekenklank", "Klankgroepen, tweetekenklank")),
            "medeklinker": ("medeklinker", L("Klankgroepen: medeklinker", "Klankgroepen, medeklinker")),
            "a-lijst": ("a-lijst", L("Klankgroepen: A-lijst", "Klankgroepen, A-lijst")),
            "eind-lange-klank": ("eind-lange-klank", L("Klankgroepen: eind lange klank", "Klankgroepen, eind lange klank")),
            "twee-klankgroepen": ("twee-klankgroepen", L("Twee klankgroepen", "Two klankgroepen")),
            "meer-categorieen": ("meer-categorieen", L("Meer categorieën", "More categories")),
        },
    },
}

# Category id → (number on the regelkaart, name, rule). The rules are quoted from the regelkaart;
# the ones without a number are its word groups, and ste/te is from the groep 5 word list only.
CATEGORIES = {
    "hakwoord": (1, "Hakwoord", "Hakwoord. Ik schrijf het woord zoals ik het hoor."),
    "speciaal-hakwoord": (1, "Speciaal hakwoord", "Speciaal hakwoord. Daar mag geen u tussen."),
    "zingwoord": (2, "Zingwoord", "Zingwoord. Net als bij ding-dong."),
    "luchtwoord": (3, "Luchtwoord", "Luchtwoord. Korte klank + cht met de ch van lucht. Behalve bij hij ligt, hij legt, hij zegt."),
    "plankwoord": (4, "Plankwoord", "Plankwoord. Daar mag geen g tussen."),
    "eer-oor-eur-woord": (5, "Eer-oor-eur-woord", "Eer-oor-eur-woord. Ik schrijf ee, oo, eu."),
    "aai-ooi-oei-woord": (6, "Aai-ooi-oei-woord", "Aai-ooi-oei-woord. Ik hoor de /j/, maar ik schrijf de i."),
    "eeuw-ieuw-woord": (7, "Eeuw-ieuw-woord", "Eeuw-ieuw-woord. Ik denk aan de u."),
    "langermaakwoord": (8, "Langermaakwoord", "Langermaakwoord. Ik hoor een /t/ aan het eind, dus langer maken. Ik hoor of ik d of t moet schrijven."),
    "voorvoegsel": (9, "Voorvoegsel", "Voorvoegsel. Ik hoor de /u/, maar ik schrijf de e."),
    "klankgroepenwoord": (10, "Klankgroepenwoord", "Klankgroepenwoord."),
    "verkleinwoord": (11, "Verkleinwoord", "Verkleinwoord."),
    "achtervoegsel": (12, "Achtervoegsel", "Achtervoegsel."),
    "kilowoord": (13, "Kilowoord", "Kilowoord. Ik hoor de /ie/, maar ik schrijf de i."),
    "komma-s-woord": (14, "Komma-s-woord", "Komma-s-woord. Eerst de komma, dan de s."),
    "centwoord": (15, "Centwoord", "Centwoord. Ik hoor de /s/, maar ik schrijf de c."),
    "komma-s-meervoud": (16, "Komma-s-meervoud", "Komma-s-meervoud. Meervoud en lange klank aan het eind: komma-s, behalve bij ee."),
    "politiewoord": (17, "Politiewoord", "Politiewoord. Ik hoor /tsie/, maar ik schrijf tie."),
    "colawoord": (18, "Colawoord", "Colawoord. Ik hoor de /k/, maar ik schrijf de c."),
    "tropisch-woord": (19, "Tropisch-woord", "Tropisch-woord. Ik hoor /ies/, maar ik schrijf isch."),
    "ei-ij": (None, "Ei-ij", ""),
    "au-ou": (None, "Au-ou", ""),
    "uw-rijtje": (None, "Woord van het uw-rijtje", "Woord van het uw-rijtje. Ik hoor de /uu/, maar ik schrijf de u."),
    "eren-enen-elen": (None, "Woord met -eren, -enen, -elen", "Woord met -eren, -enen, -elen. Ik hoor twee keer de /u/, maar ik schrijf de e."),
    "samenstelling": (None, "Samenstelling", "Samenstelling."),
    "ste-te": (None, "Woord met -ste of -te", ""),
}
LONG = {"a": "aa", "e": "ee", "o": "oo", "u": "uu"}
VERSJE = {"pech", "ach", "joch", "zich", "och", "toch", "kachel", "echo"}


def last_sound(klankgroep: str) -> tuple[str, str]:
    """The last sound of a klankgroep and what kind it is: ja → (aa, lange klank)."""
    m = re.search(r"(aa|ee|oo|uu|ie|oe|eu|ui|ou|au|ei|ij)$", klankgroep)
    if m:
        return m.group(1), "tweetekenklank"
    if klankgroep[-1] in LONG:
        return LONG[klankgroep[-1]], "lange klank"
    return klankgroep[-1], "medeklinker"


def klankgroep(word: str, kind: str = "") -> str:
    """The klankgroep the klankgroepenwoord rule is about, from the word's sound blocks: the first
    one that ends in a vowel (bo-men, bui-ten), the first one before a doubled consonant (prefixed
    `kort:`, ba-kker), or the first one that ends in a consonant (pien-ter), whichever comes first;
    or the first of the given kind (`lang`, `twee`, `kort`, `mede`). Empty if there's none."""
    blocks = sound_blocks(word)
    w = word.lower()
    starts, pos = [], 0
    for text, _ in blocks:
        starts.append(pos)
        pos += len(text)
    vowels = [i for i, (_, k) in enumerate(blocks) if k in "kltsdr"]

    def begin(v: int) -> int:
        """Where the klankgroep of vowel block v starts: after the previous vowel and all but
        the last of the consonants in between (one consonant goes along: bo-men, kin-der)."""
        prev = max((u for u in vowels if u < v), default=None)
        if prev is None:
            return 0
        between = list(range(prev + 1, v))
        return starts[between[-1]] if between else starts[v]

    found = []
    for v, nxt in zip(vowels, vowels[1:]):
        between = [blocks[j][0].lower() for j in range(v + 1, nxt)]
        text, type_ = blocks[v]
        start, end = begin(v), starts[v] + len(text)
        onset = len(between) == 2 and re.match(r"^[bcdfgkptv][lr]$", "".join(between))
        if (len(between) <= 1 or onset) and type_ in "lt":
            found.append(("lang" if type_ == "l" else "twee", w[start:end]))  # bo-men, bui-ten, ze-bra
        elif len(between) >= 2 and type_ == "k" and between[0] == between[1]:
            found.append(("kort", "kort:" + w[start:end]))  # bak-ker
        elif len(between) >= 2 and type_ in "kt":
            found.append(("mede", w[start:end + len(between[0])]))  # pien-ter
    if kind:
        return next((group for k, group in found if k == kind), "")
    return found[0][1] if found else ""


def rule(word: str, category: str, detail: str) -> str:
    """The rule for a word, as on the regelkaart, with its blanks filled in."""
    base = CATEGORIES[category][2]
    w = word.lower()
    if category == "eer-oor-eur-woord":
        for part, letters in (("eer", "ee"), ("oor", "oo"), ("eur", "eu"), ("eel", "ee")):
            if part in w:
                return f"{part.capitalize()}-woord. Ik schrijf {letters}."
    if category == "luchtwoord" and ("cht" not in w or w in VERSJE):
        return "Luchtwoord van het versje: Sippe Simon heeft weer pech. Ach, het is zo'n lekker joch."
    if category == "langermaakwoord" and w.endswith("b"):
        return "Langermaakwoord van het eind-b-rijtje, dus langer maken. Ik hoor dat ik b moet schrijven."
    if category == "klankgroepenwoord":
        # `detail` is the klankgroep, or `=kind` to find the klankgroep of that kind.
        if "+" in detail:  # the two words of a samenstelling that's also a klankgroepenwoord
            detail = ""
        detail = klankgroep(word, detail[1:]) if detail.startswith("=") else detail or klankgroep(word)
        if not detail:
            return base
        if detail.startswith("kort:"):
            group = detail[5:]
            double = w[len(group)] if w.startswith(group) and len(w) > len(group) else ""
            if double:
                return (f"Klankgroepenwoord. De klankgroep is {group}. De laatste klank is {group[-1]}. "
                        f"Dat is een korte klank. En dan schrijf ik de {double} dubbel.")
            return base
        sound, kind = last_sound(detail)
        end = {
            "lange klank": f"En dan neem ik een stukje van de {sound} weg.",
            "tweetekenklank": "En dan schrijf ik het woord zoals ik het hoor.",
            "medeklinker": "En dan schrijf ik het woord zoals ik het hoor.",
        }[kind]
        return f"Klankgroepenwoord. De klankgroep is {detail}. De laatste klank is {sound}. Dat is een {kind}. {end}"
    if category == "verkleinwoord":
        m = re.match(r"(.+?)(\w)\2etjes?$", w) or re.match(r"(.+ng)etjes?$", w)
        if m:
            return "Verkleinwoord met -etje. Ik hoor twee keer de /u/, maar ik schrijf de e."
        # pje only comes after an m (armpje); the grondwoord can be given in `detail` (krant+je).
        suffix = "pje" if w.endswith("mpje") else "tje" if w.endswith("tje") else "je"
        grond = detail if detail and "+" not in detail else w[: -len(suffix)]
        suffix = w[len(grond):]
        return f"Verkleinwoord. Grondwoord is {grond}. Dan {suffix} erachter. Ik hoor de /u/, maar ik schrijf de e."
    if category == "achtervoegsel":
        if "lijk" in w:
            return "Achtervoegsel -lijk. Ik hoor /luk/, maar ik schrijf lijk."
        return "Achtervoegsel -ig. Ik hoor /ug/, maar ik schrijf ig."
    if category == "ei-ij":
        if "ei" in w:
            return "ei. Staat op de ei-plaat, dus korte ei."
        return "ij. Staat niet op de ei-plaat, dus lange ij."
    if category == "au-ou":
        if "au" in w:
            return "au. Staat op de au-plaat, dus atje-au."
        return "ou. Staat niet op de au-plaat, dus otje-ou."
    if category == "samenstelling":
        if "+" not in detail:
            return base
        first, second = detail.split("+")
        return f"Samenstelling. 1e woord: {first}. 2e woord: {second}."
    if category == "ste-te":
        suffix = "ste" if w.endswith("ste") else "te"
        return f"Woord met -{suffix}. Eerst het grondwoord: {w[: -len(suffix)]}. Dan {suffix} erachter."
    return base


def webp_size(path: Path) -> tuple[int, int]:
    """Width and height of a WebP with alpha (a VP8X header, as ImageMagick writes it)."""
    data = path.read_bytes()[:30]
    if data[12:16] != b"VP8X":
        raise SystemExit(f"{path}: expected a WebP with a VP8X header")
    return int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1


ICONS = ROOT / "scripts" / "staal" / "icons"


def icon(category: str, out: Path) -> dict | None:
    """The category's pictogram (copied into the deck), if it has a number and a pictogram."""
    number = CATEGORIES[category][0]
    src = f"media/icons/{number}.webp"
    if not number or not (ICONS / f"{number}.webp").exists():
        return None
    (out / src).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ICONS / f"{number}.webp", out / src)
    width, height = webp_size(out / src)
    return {"src": src, "type": "image/webp", "width": width, "height": height,
            "alt": {"nl": CATEGORIES[category][1]}, "credit": "Staal, Malmberg"}


def new_id() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(10))


def read_words(path: Path) -> tuple[list[str], list[list[str]]]:
    lines = path.read_text().splitlines()
    comments = [line for line in lines if line.startswith("#")]
    rows = [line.split("\t") for line in lines if line and not line.startswith("#")][1:]
    return comments, [r + [""] * (7 - len(r)) for r in rows]


def write_words(path: Path, comments: list[str], rows: list[list[str]]) -> None:
    text = "\n".join(comments + ["id\tword\tcategory\tdetail\talso\tlist\tblokjes"] + ["\t".join(r).rstrip("\t") for r in rows])
    path.write_text(text + "\n")


def label(category: str) -> str:
    number, name, _ = CATEGORIES[category]
    return f"{number} · {name}" if number else name


def build(name: str) -> None:
    config = DECKS[name]
    words = ROOT / "scripts" / "staal" / config["words"]
    out = ROOT / "public" / "decks" / config["folder"]
    comments, rows = read_words(words)
    ids = {r[0] for r in rows if r[0]}
    for r in rows:
        if not r[0]:
            while (cid := new_id()) in ids:
                pass
            r[0] = cid
            ids.add(cid)
    write_words(words, comments, rows)

    old = out / "deck.json"
    previous = json.loads(old.read_text()) if old.exists() else {}
    audio = {c["id"]: c["fields"]["word"].get("audio") for c in previous.get("cards", [])}
    cards = []
    for cid, word, category, detail, also, lst, blokjes in rows:
        others = [a for a in also.split(",") if a]
        for c in [category, *others]:
            if c not in CATEGORIES:
                raise SystemExit(f"{word}: unknown category {c}")
        if lst and lst not in config["lists"]:
            raise SystemExit(f"{word}: unknown list {lst}")
        # A samenstelling's blokjes are those of its two words (nieuws + be-richt).
        parts = detail.split("+") if "+" in detail else []
        auto = "|".join(notation(p) for p in parts) if "".join(parts) == word.lower() == word else notation(word)
        value = {"text": word, "blocks": blokjes or auto,
                 "syllables": ""}
        value["syllables"] = staal_klankgroepen(word, parts if "".join(parts) == word else None,
                                          prefix="voorvoegsel" in [category, *others], sounds=value["blocks"])
        if "".join(b.split("/")[0] for b in value["blocks"].split("|")) != word:
            raise SystemExit(f"{word}: the blokjes {value['blocks']} don't spell the word")
        if audio.get(cid):
            value["audio"] = audio[cid]
        category_name = {"text": CATEGORIES[category][1]}
        if others:
            category_name["accept"] = [CATEGORIES[o][1] for o in others]
        fields = {
            "word": value,
            "category": category_name,
            "rule": {"text": " ".join(rule(word, c, detail) for c in [category, *others])},
        }
        if picture := icon(category, out):
            fields["icon"] = picture
        cards.append({
            "id": cid,
            "fields": fields,
            "tags": [category, *others, *([config["lists"][lst][0]] if lst else [])],
        })

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    used = {t for card in cards for t in card["tags"]}
    deck = {
        "$schema": "https://raw.githubusercontent.com/jeroenjanssens/flash/main/schema/deck.schema.json",
        "format": "flash-deck", "formatVersion": 1,
        "id": config["id"],
        "revision": previous.get("revision", 0),
        "createdAt": previous.get("createdAt", now),
        "updatedAt": previous.get("updatedAt", now),
        "title": config["title"],
        "description": config["description"],
        "color": config["color"],
        "language": "nl-NL",
        "tags": ["nederlands", "spelling", "lezen"],
        "tagNames": {
            **{c: L(label(c), label(c)) for c in CATEGORIES if c in used},
            **{tag: names for tag, names in config["lists"].values() if tag in used},
        },
        "source": config["source"],
        "voices": [
            {"id": "male", "name": L("Meester", "Sir"), "gender": "male", "lang": "nl-NL", "engine": "piper",
             "voice": "nl_NL-alex-medium", "credit": "Piper voice nl_NL-alex-medium", "license": "CC0-1.0"},
        ],
        "fields": [
            {"id": "icon", "type": "image", "optional": True, "name": L("Pictogram", "Pictogram")},
            {"id": "word", "type": "text", "lang": "nl-NL", "speak": True, "name": L("Woord", "Word")},
            {"id": "category", "type": "text", "lang": "nl", "name": L("Categorie", "Category")},
            {"id": "rule", "type": "text", "lang": "nl", "name": L("Regel", "Rule")},
        ],
        "templates": [
            {"id": "read", "name": L("Lezen", "Read aloud"),
             "description": L("Lees het woord hardop, luister en zeg of het goed was.",
                              "Read the word aloud, listen and say whether it was right."),
             "prompt": ["word"], "answer": "word", "reveal": ["icon", "category", "rule"], "methods": ["flip"]},
            {"id": "dictation", "name": L("Dictee", "Dictation"),
             "description": L("Luister en schrijf het woord.", "Listen and write the word."),
             "prompt": [{"field": "word", "as": "audio"}], "answer": "word", "reveal": ["icon", "category", "rule"],
             "methods": ["type"], "strict": True},
            {"id": "blocks", "name": L("Kleuren", "Colouring"),
             "description": L("Luister, verdeel het woord in blokjes en geef elk blokje zijn kleur.",
                              "Listen, split the word into sound blocks and give each block its colour."),
             "prompt": [{"field": "word", "as": "audio"}], "answer": "word", "methods": ["blocks"]},
            {"id": "category", "name": L("Welke categorie?", "Which category?"),
             "description": L("Wat voor woord is het?", "What kind of word is it?"),
             "prompt": ["word"], "answer": "category", "reveal": ["icon", "rule"], "methods": ["choose"]},
        ],
        "cards": cards,
    }
    # A new revision when anything but the revision and the dates changed.
    stamp = ("revision", "updatedAt", "createdAt")
    changed = {k: v for k, v in deck.items() if k not in stamp} != {k: v for k, v in previous.items() if k not in stamp}
    if changed:
        deck["revision"] = previous.get("revision", 0) + 1
        deck["updatedAt"] = now
    out.mkdir(parents=True, exist_ok=True)
    old.write_text(json.dumps(deck, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {out} ({len(cards)} cards, revision {deck['revision']})")


def main() -> None:
    names = sys.argv[1:] or [n for n in DECKS if (ROOT / "scripts" / "staal" / DECKS[n]["words"]).exists()]
    for name in names:
        if name not in DECKS:
            raise SystemExit(f"unknown deck {name} (one of {', '.join(DECKS)})")
        build(name)


if __name__ == "__main__":
    main()

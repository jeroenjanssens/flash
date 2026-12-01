# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Build the Blink Wereld deck "Familieverhalen" (public/decks/blink-wereld-familieverhalen) from
scripts/blink/familieverhalen.tsv and its pictures from scripts/blink/images*.tsv.

Three kinds of cards, told apart by their ref (<les>.<kind><number>):
- b, a begrip from the begrippenlijst: the begrip and its meaning (word for word);
- f, a fact from the themablad or the begrippenlijst: a question and a short answer;
- t, a toetsvraag: an open question and a model answer, to answer aloud and grade yourself.
Each has its own fields, so each template only applies to its own kind of card. Every lesson is a
tag (a practice set), and so is every kind.

The pictures are files on Wikimedia Commons, named in scripts/blink/images*.tsv (ref, file, note).
They are downloaded once (the Commons metadata goes into scripts/blink/credits.json, the picture
into the deck's media/ as <ref>.webp), so a rebuild only downloads new or changed files. New cards
get an id, which is written back into the TSV: ids never change, so progress is kept.

No pronunciation: the deck has no voices.

Usage: uv run scripts/make_blink_deck.py
"""

import html
import json
import re
import secrets
import string
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "scripts" / "blink"
CARDS = DATA / "familieverhalen.tsv"
CREDITS = DATA / "credits.json"
OUT = ROOT / "public" / "decks" / "blink-wereld-familieverhalen"
DECK_ID = "5c8e1f0a-2b7d-4c39-9e64-1a3f7b2d8c50"
COVER = "2.f01"  # the ref whose picture is the cover (Wilhelmina Drucker)
MAX_SIZE = 800  # longest side of a picture, in pixels
USER_AGENT = "flash-deck-builder/1.0 (educational flashcards)"
COLUMNS = ["id", "ref", "front", "back", "prompt", "accept", "confusable"]

L = lambda nl, en: {"nl": nl, "en": en}  # noqa: E731
LESSONS = {
    "1": "Een koninklijke ruzie",
    "2": "Dappere Drucker",
    "3": "Ons verleden",
    "4": "Kom in verzet",
    "5": "Rebelse jongeren",
    "6": "Nieuwe gezinnen",
}
KINDS = {"b": "begrip", "f": "feit", "t": "toetsvraag"}


def new_id() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(10))


def read_cards() -> tuple[list[str], list[dict]]:
    lines = CARDS.read_text().splitlines()
    comments = [line for line in lines if line.startswith("#")]
    rows = [line.split("\t") for line in lines if line and not line.startswith("#")]
    if rows[0] != COLUMNS:
        raise SystemExit(f"{CARDS}: expected the columns {COLUMNS}")
    cards = []
    for r in rows[1:]:
        if len(r) > len(COLUMNS):
            raise SystemExit(f"{CARDS}: too many columns in {r[1]}")
        card = dict(zip(COLUMNS, [c.strip() for c in r] + [""] * (len(COLUMNS) - len(r))))
        if not re.fullmatch(r"[1-6]\.[bft]\d\d", card["ref"]) or not card["front"] or not card["back"]:
            raise SystemExit(f"{CARDS}: bad line {r}")
        cards.append(card)
    return comments, cards


def write_cards(comments: list[str], cards: list[dict]) -> None:
    lines = comments + ["\t".join(COLUMNS)] + ["\t".join(c[k] for k in COLUMNS).rstrip("\t") for c in cards]
    CARDS.write_text("\n".join(lines) + "\n")


def read_images() -> dict[str, str]:
    """ref → Commons file title, from every scripts/blink/images*.tsv."""
    images = {}
    for path in sorted(DATA.glob("images*.tsv")):
        for line in path.read_text().splitlines()[1:]:
            if not line.strip() or line.startswith("#"):
                continue
            ref, file, *_ = line.split("\t") + [""]
            file = file.strip().removeprefix("File:").replace("_", " ")
            if re.fullmatch(r"[1-6]\.[bf]\d\d", ref.strip()) and file and "NO IMAGE" not in file:
                images[ref.strip()] = file
    return images


def fetch(url: str) -> bytes:
    """Fetch a URL, waiting and trying again when Commons asks to slow down."""
    for attempt in range(8):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = response.read()
            time.sleep(1)  # be gentle
            return data
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 7:
                raise
            wait = int(e.headers.get("Retry-After") or 0) or 5 * 2**attempt
            print(f"  (HTTP {e.code}, waiting {wait} s)")
            time.sleep(min(wait, 120))
    raise AssertionError


def api(params: dict) -> dict:
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json"})
    return json.loads(fetch(url))


def plain(text: str) -> str:
    """Commons metadata is HTML: the text without tags."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", text or ""))).strip()


def commons_info(file: str) -> dict:
    info = api({"action": "query", "titles": f"File:{file}", "prop": "imageinfo",
                "iiprop": "url|extmetadata|size", "iiurlwidth": MAX_SIZE})
    page = next(iter(info["query"]["pages"].values()))
    if "imageinfo" not in page:
        raise SystemExit(f"not on Commons: File:{file}")
    ii = page["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    value = lambda k: plain(meta.get(k, {}).get("value", ""))  # noqa: E731
    license_ = value("LicenseShortName")
    if re.search(r"\bN[CD]\b|fair use|non-free", license_, re.I):
        raise SystemExit(f"File:{file}: licence {license_} is not free enough")
    artist = value("Artist") or value("Credit") or "unknown"
    return {
        "file": file,
        "url": ii.get("thumburl") or ii["url"],
        "page": ii["descriptionurl"],
        "credit": artist[:200],
        "license": license_ or "see source",
    }


def download(url: str, out: Path) -> None:
    """The picture as WebP, at most MAX_SIZE pixels on its longest side."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "picture"
        raw.write_bytes(fetch(url))
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["magick", f"{raw}[0]", "-auto-orient", "-strip", "-resize", f"{MAX_SIZE}x{MAX_SIZE}>",
                        "-quality", "80", str(out)], check=True)


def size(path: Path) -> tuple[int, int]:
    out = subprocess.run(["magick", "identify", "-format", "%w %h", str(path)], check=True,
                         capture_output=True, text=True).stdout.split()
    return int(out[0]), int(out[1])


def pictures(cards: list[dict]) -> dict[str, dict]:
    """ref → the image field value, downloading what's new."""
    images = read_images()
    credits = json.loads(CREDITS.read_text()) if CREDITS.exists() else {}
    values = {}
    for card in cards:
        ref = card["ref"]
        if ref not in images:
            continue
        file = images[ref]
        src = f"media/{ref}.webp"
        cached = credits.get(ref)
        if not cached or cached["file"] != file or not (OUT / src).exists():
            print(f"  {ref}: File:{file}")
            cached = commons_info(file)
            download(cached["url"], OUT / src)
            credits[ref] = cached
            CREDITS.write_text(json.dumps(dict(sorted(credits.items())), indent=2, ensure_ascii=False) + "\n")
        width, height = size(OUT / src)
        values[ref] = {"src": src, "type": "image/webp", "width": width, "height": height,
                       "credit": cached["credit"], "license": cached["license"], "source": cached["page"]}
    CREDITS.write_text(json.dumps(dict(sorted(credits.items())), indent=2, ensure_ascii=False) + "\n")
    missing = [c["ref"] for c in cards if c["ref"][2] != "t" and c["ref"] not in values]
    if missing:
        print(f"  no picture for {', '.join(missing)}")
    return values


def text(value: str, accept: str = "") -> dict:
    out = {"text": value}
    if accept:
        out["accept"] = [a.strip() for a in accept.split("|") if a.strip()]
    return out


def build() -> None:
    comments, cards = read_cards()
    refs = [c["ref"] for c in cards]
    if len(set(refs)) != len(refs):
        raise SystemExit("duplicate refs")
    ids = {c["id"] for c in cards if c["id"]}
    for c in cards:
        if not c["id"]:
            while (cid := new_id()) in ids:
                pass
            c["id"] = cid
            ids.add(cid)
    write_cards(comments, cards)
    by_ref = {c["ref"]: c["id"] for c in cards}

    images = pictures(cards)
    out_cards = []
    for c in cards:
        les, kind = c["ref"][0], KINDS[c["ref"][2]]
        if kind == "begrip":
            fields = {"begrip": text(c["front"], c["accept"]), "betekenis": text(c["back"]),
                      "omschrijving": text(c["prompt"] or c["back"])}
        elif kind == "feit":
            fields = {"vraag": text(c["front"]), "antwoord": text(c["back"], c["accept"])}
        else:
            fields = {"toetsvraag": text(c["front"]), "modelantwoord": text(c["back"])}
        if c["ref"] in images:
            fields = {"image": images[c["ref"]], **fields}
        card = {"id": c["id"], "ref": c["ref"], "fields": fields, "tags": [f"les-{les}", kind]}
        if c["confusable"]:
            others = [r.strip() for r in c["confusable"].split(",") if r.strip()]
            for r in others:
                if r not in by_ref:
                    raise SystemExit(f"{c['ref']}: confusable {r} is not a card")
            card["confusable"] = [by_ref[r] for r in others]
        out_cards.append(card)

    old = OUT / "deck.json"
    previous = json.loads(old.read_text()) if old.exists() else {}
    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    nl = lambda name: {"nl": name, "en": name}  # noqa: E731
    deck = {
        "$schema": "https://raw.githubusercontent.com/jeroenjanssens/flash/main/schema/deck.schema.json",
        "format": "flash-deck", "formatVersion": 1,
        "id": DECK_ID,
        "revision": previous.get("revision", 0),
        "createdAt": previous.get("createdAt", now),
        "updatedAt": previous.get("updatedAt", now),
        "title": L("Blink Wereld – Familieverhalen", "Blink Wereld – Family stories"),
        "description": L(
            "De begrippen, de feiten en toetsvragen van het thema Familieverhalen (groep 7/8): de Grondwet "
            "van 1848, Wilhelmina Drucker, het slavernijverleden, Anton de Kom, de nozems en nieuwe gezinnen.",
            "The concepts, facts and test questions of the theme Familieverhalen (group 7/8, Dutch history): "
            "the 1848 constitution, Wilhelmina Drucker, slavery, Anton de Kom, the nozems and new families.",
        ),
        "color": "#e07b39",
        "collection": {"id": "blink-wereld-groep-7-8", "title": nl("Blink Wereld groep 7/8"), "position": 1},
        "language": "nl-NL",
        "tags": ["wereldorientatie", "geschiedenis", "burgerschap"],
        "tagNames": {
            **{f"les-{n}": nl(f"Les {n} · {title}") for n, title in LESSONS.items()},
            "begrip": L("Begrippen", "Concepts"),
            "feit": L("Feiten", "Facts"),
            "toetsvraag": L("Toetsvragen", "Test questions"),
        },
        "source": {
            "title": "Blink Wereld geïntegreerd, groep 7/8, thema Familieverhalen: themablad en begrippenlijst (versie 1.0)",
            "publisher": "Blink",
            "copyright": "Begrippenlijst en themablad: © Blink",
            "notes": "Begrippen word for word from the begrippenlijst; facts and test questions written from the "
                     "themablad and the begrippenlijst (see scripts/blink/familieverhalen.tsv). Pictures from "
                     "Wikimedia Commons, with their credit and licence on each picture.",
        },
        "fields": [
            {"id": "image", "type": "image", "optional": True, "name": L("Plaatje", "Picture")},
            {"id": "begrip", "type": "text", "lang": "nl-NL", "optional": True, "name": L("Begrip", "Concept")},
            {"id": "betekenis", "type": "text", "lang": "nl-NL", "optional": True, "name": L("Betekenis", "Meaning")},
            {"id": "omschrijving", "type": "text", "lang": "nl-NL", "optional": True,
             "name": L("Omschrijving", "Description")},
            {"id": "vraag", "type": "text", "lang": "nl-NL", "optional": True, "name": L("Vraag", "Question")},
            {"id": "antwoord", "type": "text", "lang": "nl-NL", "optional": True, "name": L("Antwoord", "Answer")},
            {"id": "toetsvraag", "type": "text", "lang": "nl-NL", "optional": True,
             "name": L("Toetsvraag", "Test question")},
            {"id": "modelantwoord", "type": "text", "lang": "nl-NL", "optional": True,
             "name": L("Antwoord", "Answer")},
        ],
        "templates": [
            {"id": "concept-to-meaning", "name": L("Wat betekent het?", "What does it mean?"),
             "description": L("Zie het begrip en zeg of kies wat het betekent.",
                              "See the concept and say or choose what it means."),
             "prompt": ["begrip", "image"], "answer": "betekenis", "methods": ["flip", "choose"]},
            {"id": "meaning-to-concept", "name": L("Welk begrip?", "Which concept?"),
             "description": L("Lees de betekenis en kies of typ het begrip.",
                              "Read the meaning and choose or type the concept."),
             "prompt": ["omschrijving", "image"], "answer": "begrip", "reveal": ["betekenis"],
             "methods": ["choose", "type", "flip"]},
            {"id": "picture-to-concept", "name": L("Plaatje → begrip", "Picture → concept"),
             "description": L("Welk begrip hoort bij het plaatje?", "Which concept goes with the picture?"),
             "prompt": ["image"], "answer": "begrip", "reveal": ["betekenis"], "methods": ["choose", "type"],
             "enabled": False},
            {"id": "fact", "name": L("Feiten", "Facts"),
             "description": L("Beantwoord een vraag over de les.", "Answer a question about the lesson."),
             "prompt": ["vraag", "image"], "answer": "antwoord", "methods": ["choose", "flip"]},
            {"id": "test-question", "name": L("Toetsvragen", "Test questions"),
             "description": L("Geef antwoord (hardop of op papier), draai de kaart om en kijk of het goed was.",
                              "Answer aloud or on paper, turn the card and check whether you were right."),
             "prompt": ["toetsvraag"], "answer": "modelantwoord", "methods": ["flip"]},
        ],
        "cards": out_cards,
    }
    if COVER in images:
        deck["cover"] = images[COVER]["src"]
    stamp = ("revision", "updatedAt", "createdAt")
    if {k: v for k, v in deck.items() if k not in stamp} != {k: v for k, v in previous.items() if k not in stamp}:
        deck["revision"] = previous.get("revision", 0) + 1
        deck["updatedAt"] = now
    OUT.mkdir(parents=True, exist_ok=True)
    old.write_text(json.dumps(deck, indent=2, ensure_ascii=False) + "\n")
    used = {f"{c['ref']}.webp" for c in cards if c["ref"] in images}
    for f in (OUT / "media").glob("*.webp") if (OUT / "media").is_dir() else []:
        if f.name not in used:
            print(f"  unused picture {f.name}")
    print(f"wrote {OUT} ({len(out_cards)} cards, revision {deck['revision']})")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        raise SystemExit(__doc__)
    build()

"""Split a Dutch word into blocks and give each block its colour, as in "taal in blokjes" (the
F&L methode): every block is one sound.

Types (the letter is used in the deck, see docs/deck-format.md):
  k  korte klinker      a e i o u in a closed klankgroep (bom-men)          green
  l  lange klinker      aa ee oo uu, and a e i o u at the end of a klankgroep (bo-men)  yellow
  t  2-teken klinker    ij ei ou au ie oe eu ui                             red
  s  stomme klinker     the e of be-, ge-, ver-, -e, -en, -el, -er, -je, …; the i of -ig;
                        the ij of -lijk                                     orange
  m  medeklinker        one letter, or ng nk ch sch schr                    blue
  d  3-teken klinker    aai ooi oei                                         double underline
  r  rest klinker       eeuw ieuw uw                                        dotted underline
  x  not a block        an apostrophe or a space

A block is written `letters/type`, and blocks are separated by `|`: "b/m|o/l|m/m|e/s|n/m".
These are rules of thumb: words they get wrong get their blocks in woorden.tsv.
"""

import re

THREE = ("eeuw", "ieuw", "aai", "ooi", "oei")
TWO = ("ij", "ei", "ou", "au", "ie", "oe", "eu", "ui")
LONG = ("aa", "ee", "oo", "uu")
CLUSTERS = ("schr", "sch", "ch", "ng", "nk")
VOWELS = "aeiou"
# Two consonants that start a klankgroep together, so the vowel before them is open: ze-bra.
ONSETS = re.compile(r"^[bcdfgkptv][lr]$")
# Consonants that close the vowel before them on their own: ka-chel, zan-ger.
CLOSING = ("ch", "ng", "nk", "sch", "schr")
# The e of a last klankgroep that ends in these consonants is a stomme e: de-ken, mor-gens.
SCHWA_END = re.compile(r"e(n|l|r|m|s|ns|ls|rs|nd|rd|nds|ms)$")
SUFFIXES = ("etjes", "etje", "tjes", "tje", "pje", "jes", "je", "lijks", "lijk", "ste", "te", "'s", "s")


def tokens(word: str) -> list[tuple[str, str]]:
    """The word in blocks, with a first guess at their type (a single vowel: 'v')."""
    w = word.lower()
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(w):
        rest = w[i:]
        if not rest[0].isalpha():
            out.append((word[i], "x"))
            i += 1
            continue
        # uw only when no vowel follows (huwelijk is hu-we-lijk).
        if rest.startswith("uw") and not (len(rest) > 2 and rest[2] in VOWELS):
            out.append((word[i : i + 2], "r"))
            i += 2
            continue
        for group, kind in ((THREE, None), (TWO, "t"), (LONG, "l"), (CLUSTERS, "m")):
            match = next((g for g in group if rest.startswith(g)), None)
            if match:
                kind = kind or ("r" if match.endswith("w") else "d")
                out.append((word[i : i + len(match)], kind))
                i += len(match)
                break
        else:
            out.append((word[i], "v" if rest[0] in VOWELS else "m"))
            i += 1
    return out


def is_vowel(kind: str) -> bool:
    return kind in "vltdrs"


def blocks(word: str) -> list[tuple[str, str]]:
    """The blocks of a word and their types."""
    toks = tokens(word)
    w = word.lower()
    n = len(toks)
    starts = []
    pos = 0
    for text, _ in toks:
        starts.append(pos)
        pos += len(text)
    vowel_idx = [i for i, (_, k) in enumerate(toks) if is_vowel(k)]
    letters = [t.lower() for t, _ in toks]
    out = []
    for i, (text, kind) in enumerate(toks):
        if kind != "v":
            # -lijk: the ij is a stomme klinker.
            if text.lower() == "ij" and re.search(r"lijk(s|e)?$", w[: starts[i] + 4 + 2]) and w[starts[i] - 1 : starts[i]] == "l":
                kind = "s"
            out.append((text, kind))
            continue
        v = text.lower()
        at, end = starts[i], starts[i] + 1
        after = w[end:]
        before = w[:at]
        # The consonants up to the next vowel.
        following = []
        j = i + 1
        while j < n and not is_vowel(toks[j][1]) and toks[j][1] != "x":
            following.append(letters[j])
            j += 1
        next_vowel = j < n and is_vowel(toks[j][1])
        others = [k for k in vowel_idx if k != i]
        schwa = False
        if v == "e":
            stem = w
            for suffix in SUFFIXES:
                if stem.endswith(suffix) and len(stem) > len(suffix) + 2:
                    stem = stem[: -len(suffix)]
                    break
            if end == len(w) and others:
                schwa = True  # -e: code, droge, aapje
            elif at == 1 and w[:1] in "bg" and following and next_vowel and len(w) > 4:
                schwa = True  # be-, ge-
            elif at == 1 and w[:1] in "bg" and not following and next_vowel and len(w) > 5:
                schwa = True  # be- before a vowel: be-ant-woor-den
            elif i > 0 and is_vowel(toks[i - 1][1]) and others:
                schwa = True  # right after another vowel: ei-e-ren, ooi-e-vaar, schreeu-we-rig
            elif w.startswith("ver") and at == 1 and len(w) > 5:
                schwa = True  # ver-
            elif re.match(r"(r|n|l)en$", after) and before and before[-1] not in VOWELS and others and i > vowel_idx[0]:
                schwa = True  # -eren, -enen, -elen: schit-te-ren
            elif after.startswith("tje") or after.startswith("lijk") or after.startswith("ring"):
                schwa = True  # -etje, -elijk, -ering
            elif at < len(stem) and SCHWA_END.match(stem[at:]) and i > vowel_idx[0]:
                schwa = True  # -en, -el, -er, -em, -es, -ens, -end: de-ken, mor-gens
            elif re.match(r"(n|l|r|m|s)$", after) and i > vowel_idx[0]:
                schwa = True
        elif v == "i" and re.match(r"g(e|en|s)?$", after) and others and i > vowel_idx[0]:
            schwa = True  # -ig, -ige, -igen
        if schwa:
            out.append((text, "s"))
            continue
        # Open (long) or closed (short): what comes before the next vowel.
        if not following:
            open_ = True  # at the end, or right before another vowel: ja, pi-a-no
        elif len(following) == 1 and next_vowel and following[0] not in CLOSING:
            open_ = True  # bo-men
        elif len(following) == 2 and next_vowel and ONSETS.match("".join(following)):
            open_ = True  # ze-bra
        else:
            open_ = False
        # One letter, closed off by consonants and no other vowel: a short vowel (kat).
        out.append((text, "l" if open_ else "k"))
    return out


def notation(word: str) -> str:
    return "|".join(f"{t}/{k}" for t, k in blocks(word))


# Two or three consonants that start a klankgroep together (ze-bra, mon-ster, ge-schikt).
ONSET_PAIRS = {"bl", "br", "dr", "fl", "fr", "gl", "gr", "kl", "kn", "kr", "pl", "pr", "sl", "sm", "sn",
               "sp", "st", "tr", "vl", "vr", "wr", "zw", "sch", "schr", "spr", "str", "spl", "sk"}


def klankgroepen(word: str, parts: list[str] | None = None, prefix: bool = False,
                 sounds: str | None = None) -> str:
    """The word split into klankgroepen, with `|` between them: bo|men, bo|mmen, zing|en, ijs|baan.

    The klankgroepen are the ones you hear, as in Staal: between two vowels, one consonant goes to
    the next klankgroep (bo-men), and so does a doubled one (bo-mmen, ba-kker: the klankgroep ends
    in its short vowel, the doubling belongs to the next); of two or more others, the last one
    goes, or a pair (or trio) that can start a klankgroep (ze-bra, mon-ster). A klankgroep ends
    after the whole ng, nk or ch, which are one sound (zing-en, bank-en, lach-en: Squla,
    https://www.squla.nl/spelling/klankgroepen); the w of eeuw, ieuw and uw before a vowel is
    split off (eeu-wen).
    A samenstelling is split between its words first (`parts`), ver- before a vowel stays together
    (ver-eist), and nothing is split across a space or an apostrophe. `sounds` are the word's
    blokjes (a notation, e.g. corrected by hand: pri-eel), so both agree on what the sounds are.
    """
    if sounds:
        given = [tuple(b.split("/")) for b in sounds.split("|")]
        if "".join(t for t, _ in given) != word:
            sounds = None
    if parts and "".join(parts) == word and len(parts) > 1:
        out, at = [], 0
        for p in parts:  # each word with its own blokjes
            out.append(klankgroepen(p, sounds=_slice(sounds, at, at + len(p))))
            at += len(p)
        return "|".join(out)
    w = word.lower()
    # A voorvoegsel comes off first (be-sprin-gen, ge-re-kend), and so does the ending of a
    # verkleinwoord (nieuw-tje, schaap-je, man-ne-tje).
    # ver- with a stomme e is always a voorvoegsel (ver-ra-ssing); be- and ge- only when the word
    # is in that category (be-ste is not).
    if w.startswith("ver") and len(w) > 5 and blocks(word)[1] == (word[1], "s"):
        return word[:3] + "|" + klankgroepen(word[3:], sounds=_slice(sounds, 3, len(word)))
    if prefix:
        for pre in ("ver", "be", "ge"):
            if w.startswith(pre) and len(w) > len(pre) + 2:
                return word[: len(pre)] + "|" + klankgroepen(
                    word[len(pre):], sounds=_slice(sounds, len(pre), len(word)))
    m = re.search(r"(tjes|tje|pjes|pje|jes|je)$", w)
    if m and m.start() >= 2:
        before = w[m.start() - 1]
        # -tje after a vowel or l, n, r, w (baan-tje); -pje after m (arm-pje); else -je (beest-je).
        short_t = before in "aeiou" and m.start() >= 2 and w[m.start() - 2] not in "aeiouy"
        if m.group(1).startswith("t") and (before not in "aeiouylnrw" or short_t):  # pet-je
            m = re.search(r"(jes|je)$", w)
        elif m.group(1).startswith("p") and before != "m":
            m = re.search(r"(jes|je)$", w)
        stem = word[: m.start()]
        if any(ch in "aeiouy" for ch in stem.lower()):
            return klankgroepen(stem, sounds=_slice(sounds, 0, len(stem))) + "|" + word[m.start():]
    # Letters and vowel blocks (aa, ui, eeu), each marked vowel or not.
    units: list[tuple[str, bool]] = []
    toks = [(t, "v" if k in "kls" else k) for t, k in given] if sounds else tokens(word)
    for i, (text, kind) in enumerate(toks):
        nxt_vowel = i + 1 < len(toks) and toks[i + 1][1] in "vltdrs"
        if kind == "r" and nxt_vowel:
            units += [(text[:-1], True), (text[-1], False)]  # eeu-wen
        else:
            units.append((text, kind in "vltdrs"))
    vowels = [i for i, (_, v) in enumerate(units) if v]
    cuts = set()
    for a, b in zip(vowels, vowels[1:]):
        between = list(range(a + 1, b))
        letters = [units[j][0].lower() for j in between]
        if any(not t.isalpha() for t in letters):
            continue  # a space or an apostrophe
        if not between:
            cuts.add(b)  # pi-a-no
            continue
        if letters == ["ng"] or letters == ["nk"] or (letters == ["ch"] and len(units[a][0]) == 1):
            cuts.add(b)  # zing-en, bank-en, lach-en: the klankgroep ends after the whole sound
            continue
        take = 1  # how many consonants go to the next klankgroep
        if len(letters) >= 2 and letters[0] == letters[1]:
            take = len(letters)  # bo-mmen: the klankgroep you hear ends in the short vowel
        elif len(letters) == 2 and re.fullmatch(r"[bcdfgkptvw][lr]", "".join(letters)):
            take = 2  # ze-bra, pa-troon (but bes-te, ver-ras-sing)
        elif len(letters) >= 3:
            for n in (3, 2):
                if "".join(letters[-n:]) in ONSET_PAIRS and n < len(letters):
                    take = n  # mon-ster, kap-ster
                    break
        cuts.add(between[len(letters) - take])
    out = ""
    for i, (text, _) in enumerate(units):
        out += ("|" if i in cuts else "") + text
    return out


def _slice(sounds: str | None, start: int, end: int) -> str | None:
    """The blokjes of letters start..end of a word, if they don't cut a block in two."""
    if not sounds:
        return None
    out, at = [], 0
    for b in sounds.split("|"):
        text = b.split("/")[0]
        if at >= start and at + len(text) <= end:
            out.append(b)
        elif at < end and at + len(text) > start:
            return None
        at += len(text)
    return "|".join(out) or None



VOWEL_LETTERS = "aeiouy"


def _cuts(groups: str) -> set[int]:
    """Where a `|`-separated split cuts the word (letter positions)."""
    cuts, at = set(), 0
    for g in groups.split("|")[:-1]:
        at += len(g)
        cuts.add(at)
    return cuts


def _hyphenation(word: str) -> set[int] | None:
    """Where the Dutch hyphenation patterns (OpenTaal, as in LibreOffice) cut the word, or None
    without pyphen. Each run of letters separately (not across a space or an apostrophe)."""
    try:
        import pyphen
    except ImportError:
        return None
    dic = pyphen.Pyphen(lang="nl_NL", left=1, right=1)
    cuts = set()
    for m in re.finditer(r"[^\W\d_]+", word):
        hyphenated = dic.inserted(m.group(0).lower(), hyphen="|")
        cuts |= {m.start() + c for c in _cuts(hyphenated)}
    return cuts


# Words whose klankgroepen you hear differently from how they're hyphenated (met-een).
HEARD = {"meteen": "me|teen", "ingang": "in|gang", "ingooien": "in|gooi|en", "inkorten": "in|kor|ten"}


def staal_klankgroepen(word: str, parts: list[str] | None = None, prefix: bool = False,
                       sounds: str | None = None) -> str:
    """The klankgroepen as Staal teaches them: the official hyphenation (it knows where the words
    of a samenstelling, a voorvoegsel or an ending start: op-luch-ting, links-af, draag-lijk),
    with what you hear instead where they differ:
    - a doubled consonant goes with the next klankgroep: bom-men → bo-mmen (only a doubling
      within a word, not where two words meet: hand-doek, ver-ras-sing → ver-ra-ssing);
    - two vowels next to each other are in two klankgroepen: di-a-mant, o-pa, ra-di-o (the
      patterns don't cut off one letter near the edge of a word);
    - the ending of a verkleinwoord is a klankgroep: hark-je, vink-jes, pet-je; the patterns
      only decide between -tje and -je (krant-je, kraan-tje);
    - a klankgroep needs a vowel: knap-st is knapst.
    Without the patterns (no pyphen), the rules of `klankgroepen` alone."""
    if word.lower() in HEARD:
        return HEARD[word.lower()]
    ours = klankgroepen(word, parts, prefix, sounds)
    reference = _hyphenation(word)
    if reference is None:
        return ours
    w = word.lower()
    n = len(w)
    mine = _cuts(ours)
    cuts = set(reference)
    # Doubled consonants: bom-men → bo-mmen, where our rules put the cut there too.
    cuts = {c - 1 if 0 < c < n and w[c - 1] == w[c] and w[c] not in VOWEL_LETTERS and c - 1 in mine
            else c for c in cuts}
    # ng, nk and ch are one sound, which ends the klankgroep (zing-en, bank-en, lach-en), where our
    # rules say so too (not where two words meet: wijn-glas, een-den-kooi).
    cuts = {c + 1 if 0 < c < n - 1 and w[c - 1:c + 1] in ("ng", "nk") and c + 1 in mine
            else c + 2 if w[c:c + 2] == "ch" and c + 2 in mine
            else c for c in cuts}
    # Two vowels next to each other: our cut between them (pi-a-no).
    cuts |= {c for c in mine if w[c - 1] in VOWEL_LETTERS and w[c] in VOWEL_LETTERS}
    # One letter at the start or end of a run of letters: our cut there (o-pa, 's a-vonds); and a
    # klankgroep that's one vowel, also inside a samenstelling (van-a-vond, te-gen-o-ver).
    for run in re.finditer(r"[^\W\d_]+", w):
        cuts |= {c for c in mine if c - run.start() == 1 or run.end() - c == 1}
    at = 0
    for group in ours.split("|"):
        if len(group) == 1 and group.lower() in VOWEL_LETTERS:
            cuts |= {at, at + 1}
        at += len(group)
    # The ending of a verkleinwoord: ours, unless the patterns say -je where we said -tje.
    m = re.search(r"(tjes|tje|pjes|pje|jes|je)$", w)
    if m:
        ending = max((c for c in mine if c >= n - 5), default=None)
        if ending is not None:
            near = {c for c in cuts if abs(c - ending) <= 1 and c >= n - 5}
            pattern = next(iter(near), None)
            if pattern == ending + 1 and w[ending] == "t":
                ending = pattern  # krant-je
            cuts = (cuts - near) | {ending}
    # Never inside a sound that's one block (ie in pri-eel stays whole; ng and nk may be cut where two
    # words meet, and eeu-w before a vowel).
    if sounds:
        at = 0
        for b in sounds.split("|"):
            text, kind = b.split("/")
            if len(text) > 1 and not (kind == "m" and text.lower() in ("ng", "nk")) and kind != "r":
                cuts -= set(range(at + 1, at + len(text)))
            at += len(text)
    # A klankgroep that starts with one vowel, a consonant and a vowel is two (te-gen-o-ver).
    for c in sorted(cuts | {0}):
        g = w[c:min((x for x in cuts if x > c), default=n)]  # up to the next klankgroep
        if len(g) > 3 and g[0] in VOWEL_LETTERS and g[1] not in VOWEL_LETTERS and g[2] in VOWEL_LETTERS \
                and g[1:3] not in ("ij",) and not (c > 0 and w[c - 1] in VOWEL_LETTERS):
            cuts.add(c + 1)
    # Every klankgroep has a vowel: drop cuts that leave one without (knap-st).
    ordered = sorted(c for c in cuts if 0 < c < n)
    kept = []
    for c in ordered:
        start = kept[-1] if kept else 0
        if any(ch in VOWEL_LETTERS for ch in w[start:c]):
            kept.append(c)
    while kept and not any(ch in VOWEL_LETTERS for ch in w[kept[-1]:]):
        kept.pop()
    out, prev = [], 0
    for c in kept:
        out.append(word[prev:c])
        prev = c
    out.append(word[prev:])
    return "|".join(out)

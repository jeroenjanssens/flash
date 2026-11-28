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

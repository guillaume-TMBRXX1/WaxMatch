"""Nettoyage des textes Discogs (balises [a=…], [l=…], [url=…]…) et des noms d'artistes."""

import re

_SUFFIX = re.compile(r"\s+\(\d+\)$")  # "Booker T. Jones (2)" : homonymes numérotés sur Discogs
_URL = re.compile(r"\[url=[^\]]*\](.*?)\[/url\]", re.IGNORECASE | re.DOTALL)
_NAMED = re.compile(r"\[[alrm]=([^\]]+)\]", re.IGNORECASE)  # [a=Otis Redding] -> Otis Redding
_BY_ID = re.compile(r"\[[alrm]\d+\]", re.IGNORECASE)  # [a12345] : renvoi sans nom, retiré
_STYLE = re.compile(r"\[/?(?:b|i|u|s)\]", re.IGNORECASE)


def clean_name(name: str | None) -> str:
    name = (name or "").strip().rstrip("*").strip()
    return _SUFFIX.sub("", name)


def clean_profile(text: str | None, limit: int | None = None) -> str:
    """Texte lisible : balises Discogs retirées, renvois nommés gardés, espaces resserrés."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    text = _URL.sub(r"\1", text)
    text = _NAMED.sub(lambda m: clean_name(m.group(1)), text)
    text = _BY_ID.sub("", text)
    text = _STYLE.sub("", text)
    text = re.sub(r"[ \t]+([,.;:])", r"\1", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if limit and len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0]
        text = f"{cut}…"
    return text


def join_fr(items: list[str]) -> str:
    """["A", "B", "C"] -> "A, B et C"."""
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} et {items[-1]}"

"""Accueil critique d'un album, d'après Wikipedia.

Les critiques elles-mêmes (AllMusic, Pitchfork, Rolling Stone…) sont protégées et n'ont pas d'API.
Wikipedia en fait la synthèse sous licence libre (CC BY-SA), avec ses sources :

- le tableau des notes des médias (modèles « Album ratings » / « Music ratings ») ;
- la partie « Critical reception » (ou « Accueil critique »), où chaque critique est résumée avec
  une courte citation, son média, son auteur et le lien de l'article.

On en tire les notes, une ou deux critiques mises en avant (traduites en français, avec leur source
et le lien vers la critique complète) et une synthèse de l'accueil. Une requête par article, gardée
en cache comme le reste de l'onglet Culture.
"""

from __future__ import annotations

import logging
import re
from urllib.parse import quote

from app.culture.models import AlbumStory, MbLink, Rating, Reception, Review
from app.culture.sources import Sources, wikipedia_page
from app.spotify.normalize import fold

log = logging.getLogger("waxmatch.culture")

RATING_TEMPLATES = ("album ratings", "music ratings", "critiques presse", "infobox critiques presse")
AGGREGATORS = {"mc": "Metacritic", "adm": "AnyDecentMusic?", "aoty": "Album of the Year"}
RECEPTION_TITLES = {
    "en": ("critical reception", "reception", "critical response", "reviews", "release and reception"),
    "fr": ("accueil critique", "accueil", "critiques", "réception critique", "réception"),
}
# Médias mis en avant de préférence (les plus lus ou les plus spécialisés).
PRIORITY = ["Rolling Stone", "Pitchfork", "AllMusic", "The Guardian", "NME", "Mojo", "Q", "Uncut", "Spin",
            "DownBeat", "The Wire", "The Village Voice", "Entertainment Weekly", "Les Inrockuptibles",
            "Télérama", "Rock & Folk", "Libération", "Le Monde", "Jazz Magazine", "The New York Times",
            "Melody Maker", "Record Collector", "The Independent", "Slant Magazine", "Stereogum",
            "Resident Advisor", "Mixmag", "Fact", "The A.V. Club", "Exclaim!", "PopMatters", "Consequence"]
LETTERS = {"A+": 1.0, "A": 0.95, "A-": 0.9, "B+": 0.85, "B": 0.8, "B-": 0.75, "C+": 0.7, "C": 0.65, "C-": 0.6,
           "D+": 0.55, "D": 0.5, "D-": 0.45, "E": 0.3, "F": 0.2}
QUOTE = re.compile(r"\"[^\"]{12,}\"|“[^”]{12,}”|«[^»]{12,}»")
REF = re.compile(r"<ref(?:\s[^>]*?)?/>|<ref(?:\s[^>]*)?>.*?</ref\s*>", re.S | re.I)
REF_GROUP = re.compile(r"(?:(?:<ref(?:\s[^>]*?)?/>|<ref(?:\s[^>]*)?>.*?</ref\s*>|\{\{\s*(?:sfn|r)\s*\|[^{}]*\}\})\s*)+",
                       re.S | re.I)
HEADING = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$", re.M)


# --------------------------------------------------------------------------- wikitext


def _balanced_end(text: str, start: int, opener: str = "{{", closer: str = "}}") -> int:
    """Fin (exclue) du bloc ouvert en `start`, en tenant compte des imbrications."""
    depth, i = 0, start
    while i < len(text):
        if text.startswith(opener, i):
            depth += 1
            i += len(opener)
        elif text.startswith(closer, i):
            depth -= 1
            i += len(closer)
            if depth == 0:
                return i
        else:
            i += 1
    return len(text)


def find_templates(text: str, names: tuple[str, ...]) -> list[tuple[int, int]]:
    spans = []
    for m in re.finditer(r"\{\{\s*([^|{}\n]+?)\s*(?=[|}\n])", text):
        if m.group(1).strip().lower().replace("_", " ") in names:
            spans.append((m.start(), _balanced_end(text, m.start())))
    return spans


def split_params(body: str) -> dict[str, str]:
    """Paramètres d'un modèle (le texte entre {{ et }}), sans couper dans les modèles, liens ou refs imbriqués."""
    parts, depth, ref, current, i = [], 0, False, [], 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["):
            depth += 1
        elif two in ("}}", "]]"):
            depth -= 1
        if two in ("{{", "[[", "}}", "]]"):
            current.append(two)
            i += 2
            continue
        if body.startswith("<ref", i) and not re.match(r"<ref[^>]*/>", body[i:i + 300]):
            ref = True
        elif body.startswith("</ref", i):
            ref = False
        if body[i] == "|" and depth == 0 and not ref:
            parts.append("".join(current))
            current = []
        else:
            current.append(body[i])
        i += 1
    parts.append("".join(current))
    params: dict[str, str] = {}
    for n, part in enumerate(parts[1:], start=1):
        key, sep, value = part.partition("=")
        if sep and re.fullmatch(r"\s*[\w\- ]+\s*", key):
            params[key.strip().lower()] = value.strip()
        else:
            params[str(n)] = part.strip()
    return params


def ref_definitions(text: str) -> dict[str, str]:
    """Contenu des références nommées (<ref name="x">…</ref>), pour les rappels <ref name="x"/>."""
    defs = {}
    for m in re.finditer(r"<ref\s+[^>]*?name\s*=\s*\"?([^\">/]+?)\"?\s*(?:group=[^>]*)?>(.*?)</ref\s*>", text, re.S | re.I):
        defs.setdefault(m.group(1).strip(), m.group(2))
    return defs


def _ref_contents(group: str, defs: dict[str, str]) -> list[str]:
    out = []
    for m in REF.finditer(group):
        tag = m.group(0)
        inner = re.match(r"<ref[^>]*>(.*?)</ref", tag, re.S | re.I)
        if inner:
            out.append(inner.group(1))
            continue
        name = re.search(r"name\s*=\s*\"?([^\">/]+?)\"?\s*/?>", tag)
        if name and name.group(1).strip() in defs:
            out.append(defs[name.group(1).strip()])
    return out


def citation(content: str) -> dict[str, str | None]:
    """Média, auteur, date et lien d'une référence (modèle {{cite …}} ou lien brut)."""
    cite = next((split_params(content[a + 2:b - 2]) for a, b in
                 [(m.start(), _balanced_end(content, m.start()))
                  for m in re.finditer(r"\{\{\s*cite", content, re.I)]), {})
    url = cite.get("url") or ""
    if not url.startswith("http"):
        m = re.search(r"\[(https?://[^\s\]]+)", content)
        allmusic = re.search(r"\{\{\s*allmusic\s*\|[^{}]*?class\s*=\s*(\w+)[^{}]*?\|\s*id\s*=\s*([\w-]+)", content, re.I)
        url = m.group(1) if m else (f"https://www.allmusic.com/{allmusic.group(1)}/{allmusic.group(2)}" if allmusic else "")
    last = cite.get("last") or cite.get("last1") or ""
    first = cite.get("first") or cite.get("first1") or ""
    author = plain(f"{first} {last}".strip() or cite.get("author") or cite.get("author1") or "")
    if not cite:  # référence écrite à la main : « Erlewine, Stephen Thomas. [lien Titre]. AllMusic. »
        m = re.match(r"\s*([A-Z][\w'’-]+),\s+([A-Z][\w.'’ -]{1,40}?)\.\s", plain(content))
        author = f"{m.group(2)} {m.group(1)}" if m else ""
    work = next((cite[k] for k in ("work", "website", "magazine", "newspaper", "journal", "publisher") if cite.get(k)), "")
    date = cite.get("date") or cite.get("year") or ""
    year = re.search(r"\b(1[89]\d\d|20\d\d)\b", date)
    return {"url": url or None, "author": author or None, "work": plain(work) or None,
            "date": year.group(1) if year else None}


def _template_text(m: re.Match) -> str:
    params = split_params(m.group(1))
    name = (params.get("0") or m.group(1).split("|", 1)[0]).strip().lower()
    if name in ("'", "' \"", "'\"", "\"'"):
        return "’"  # apostrophe collée à l'italique : typographique, pour survivre au retrait des 
    if name in ("lang", "langue", "nowrap", "nobr", "ill", "small", "sic", "as written", "lien", "date", "w"):
        values = [v for k, v in params.items() if k.isdigit()]
        return values[-1] if values and name in ("lang", "langue") else (values[0] if values else "")
    if name in ("-", "mdash", "ndash", "snd", "spaced ndash"):
        return " – "
    return ""


def plain(wikitext: str) -> str:
    """Texte lisible à partir de wikitexte (liens, gras, modèles, références retirés)."""
    text = re.sub(r"<!--.*?-->", "", wikitext or "", flags=re.S)
    text = REF.sub("", text)
    text = re.sub(r"\{\|.*?\|\}", "", text, flags=re.S)  # tableaux
    for _ in range(6):  # modèles, du plus intérieur au plus extérieur
        new = re.sub(r"\{\{([^{}]*)\}\}", _template_text, text)
        if new == text:
            break
        text = new
    text = re.sub(r"\[\[(?:File|Image|Fichier|Category|Catégorie):[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://[^\s\]]+\s+([^\]]+)\]", r"\1", text)
    text = re.sub(r"\[https?://[^\]]+\]", "", text)
    text = re.sub(r"'{2,}", "", text)
    text = re.sub(r"</?[a-zA-Z][^>]*>", "", text)
    text = text.replace("&nbsp;", " ").replace("&ndash;", "–").replace("&mdash;", "—")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" +([,.;:!?)])", r"\1", text)
    return text.strip()


def sections(text: str) -> list[tuple[str, int, str]]:
    """(titre, niveau, contenu) de chaque partie, sous-parties comprises."""
    heads = list(HEADING.finditer(text))
    out = []
    for i, h in enumerate(heads):
        level = len(h.group(1))
        end = next((n.start() for n in heads[i + 1:] if len(n.group(1)) <= level), len(text))
        out.append((plain(h.group(2)), level, text[h.end():end]))
    return out


def reception_section(text: str, lang: str) -> str | None:
    found = sections(text)
    for wanted in RECEPTION_TITLES[lang]:
        for title, _, body in found:
            folded = fold(title)
            if folded == fold(wanted) or (fold(wanted) in folded and len(wanted) > 8):
                return body
    return None


# --------------------------------------------------------------------------- notes


def score_text(raw: str) -> tuple[str, float | None] | None:
    """« {{Rating|4.5|5}} » → (« 4,5/5 », 0.9) ; « 9.6/10 » ; « A− »."""
    text = REF.sub("", raw or "")
    m = re.search(r"\{\{\s*rating\s*\|\s*([\d.,]+)\s*\|\s*([\d.,]+)", text, re.I)
    m = m or re.search(r"\{\{\s*rating-(\d+)\s*\|\s*([\d.,]+)", text, re.I)
    if m and "rating-" in m.group(0).lower():
        got, out_of = m.group(2), m.group(1)
    elif m:
        got, out_of = m.group(1), m.group(2)
    else:
        flat = plain(text)
        m = re.search(r"([\d.,]+)\s*/\s*([\d.,]+)", flat)
        if m:
            got, out_of = m.group(1), m.group(2)
        else:
            letter = flat.replace("−", "-").replace("–", "-").strip().upper()
            letter = re.sub(r"\s+", "", letter)
            if letter in LETTERS:
                return letter.replace("-", "−"), LETTERS[letter]
            return (flat, None) if 0 < len(flat) <= 24 else None
    try:
        value = float(got.replace(",", ".")) / float(out_of.replace(",", "."))
    except (ValueError, ZeroDivisionError):
        return None
    fr = lambda n: n.replace(".", ",").removesuffix(",0")  # noqa: E731
    return f"{fr(got)}/{fr(out_of)}", round(min(value, 1.0), 3)


def ratings(text: str) -> tuple[list[Rating], str | None]:
    defs = ref_definitions(text)
    out: list[Rating] = []
    aggregate = None
    for start, end in find_templates(text, RATING_TEMPLATES):
        params = split_params(text[start + 2:end - 2])
        for key, name in AGGREGATORS.items():
            if params.get(key) and not aggregate:
                score = score_text(params[key])
                if score:
                    aggregate = f"{name} : {score[0]}"
        n = 1
        while f"rev{n}" in params:
            name = plain(params[f"rev{n}"])
            raw = params.get(f"rev{n}score") or params.get(f"rev{n} score") or ""
            score = score_text(raw)
            if name and score and not any(r.publication == name for r in out):
                url = next((c["url"] for c in map(citation, _ref_contents(raw, defs)) if c["url"]), None)
                out.append(Rating(publication=name, score=score[0], value=score[1], url=url))
            n += 1
    return out, aggregate


# --------------------------------------------------------------------------- critiques


def _chunks(body: str) -> list[tuple[str, str]]:
    """Découpe une partie en passages suivis de leurs références : (wikitexte du passage, références)."""
    out, last = [], 0
    for m in REF_GROUP.finditer(body):
        out.append((body[last:m.start()], m.group(0)))
        last = m.end()
    out.append((body[last:], ""))
    return out


def _clean_body(body: str) -> str:
    for start, end in reversed(find_templates(body, RATING_TEMPLATES)):
        body = body[:start] + body[end:]
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"^\s*\[\[(?:File|Image|Fichier):.*$", "", body, flags=re.M | re.I)
    body = re.sub(r"\{\|.*?\|\}", "", body, flags=re.S)
    # Citation en encadré annoncée par « X a écrit : » : remise dans le texte ; autres encadrés retirés.
    for start, end in reversed(find_templates(body, ("quote", "blockquote", "quote box", "citation bloc", "pull quote",
                                                     "listen", "multiple image"))):
        before = body[:start].rstrip()
        params = split_params(body[start + 2:end - 2])
        quoted = params.get("text") or params.get("quote") or params.get("citation") or params.get("1") or ""
        if before.endswith(":") and quoted:
            refs = "".join(REF.findall(quoted))
            body = f'{before} "{REF.sub("", quoted).strip()}"{refs}{body[end:]}'
        else:
            body = body[:start] + body[end:]
    body = HEADING.sub("\n\n", body)
    return body


def _publication(text: str, cite: dict, known: list[str]) -> str | None:
    folded = fold(text)
    hits = [(folded.find(fold(p)), p) for p in known if len(fold(p)) > 1 and re.search(
        rf"(?<![\w]){re.escape(fold(p))}(?![\w])", folded)]
    if hits:
        return min(hits)[1]
    return cite.get("work")


def _priority(name: str) -> int:
    folded = fold(name)
    for i, p in enumerate(PRIORITY):
        if fold(p) == folded or folded.startswith(fold(p) + " "):
            return len(PRIORITY) - i
    return 0


def _trim(text: str, limit: int = 520) -> str:
    if len(text) <= limit:
        return text
    sentences = re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"”»]))\s+(?=[A-Z«“\"À-Ý])", text)
    out = ""
    for s in sentences:
        if out and len(out) + len(s) > limit:
            break
        out = f"{out} {s}".strip()
    out = out if len(out) <= limit + 200 else out[:limit].rsplit(" ", 1)[0] + "…"
    if out.count('"') % 2:  # citation coupée : on la referme
        out = out.rstrip(" .") + '…"'
    return out


def highlights(body: str, defs: dict[str, str], rated: list[Rating], limit: int = 2) -> tuple[list[Review], list[str]]:
    """Les critiques à mettre en avant, et les passages correspondants (à retirer de la synthèse)."""
    known = [r.publication for r in rated] + PRIORITY
    candidates = []
    for order, (chunk, refs) in enumerate(_chunks(_clean_body(body))):
        text = plain(chunk).strip()
        text = text.split("\n\n")[-1].strip() if "\n\n" in text else text  # le paragraphe qui porte la référence
        if not QUOTE.search(text) or len(text) < 60:
            continue
        cites = [citation(c) for c in _ref_contents(refs, defs)]
        cite = next((c for c in cites if c["url"]), cites[0] if cites else {})
        pub = _publication(text, cite, known)
        if not pub or any(fold(a) in fold(pub) for a in AGGREGATORS.values()):
            continue
        rating = next((r for r in rated if fold(r.publication) == fold(pub)), None)
        author = cite.get("author")
        if author and fold(author.split()[-1]) not in fold(text) and fold(cite.get("work") or "") != fold(pub):
            author = None  # la référence parle d'un autre article
        score = 3 * bool(rating) + _priority(pub) / 10 + bool(cite.get("url") or (rating and rating.url))
        score += 0.5 * bool(author) + (1 if 80 <= len(text) <= 520 else -1)
        candidates.append((score, order, Review(
            publication=pub, author=author, date=cite.get("date"), score=rating.score if rating else None,
            excerpt=_trim(text), url=cite.get("url") or (rating.url if rating else None),
        ), text))
    # D'abord une critique fidèle au consensus des notes, puis la meilleure autre voix (qui peut le contredire).
    values = sorted(r.value for r in rated if r.value is not None)
    consensus = values[len(values) // 2] if values else None
    value_of = {fold(r.publication): r.value for r in rated}

    def representative(c) -> bool:
        value = value_of.get(fold(c[2].publication))
        return consensus is None or value is None or value >= consensus - 0.1

    ranked = sorted(candidates, key=lambda c: (-c[0], c[1]))
    ranked = [c for c in ranked if representative(c)][:1] + ranked
    chosen, pubs = [], set()
    for score, order, review, text in ranked:
        if fold(review.publication) in pubs:
            continue
        pubs.add(fold(review.publication))
        chosen.append((order, review, text))
        if len(chosen) == limit:
            break
    chosen.sort(key=lambda c: c[0])  # dans l'ordre de l'article (souvent : à la sortie, puis avec le recul)
    return [c[1] for c in chosen], [c[2] for c in chosen]


def summary(body: str, used: list[str], limit: int = 1400) -> str:
    """Synthèse de l'accueil : les premiers paragraphes, sans les passages déjà mis en avant."""
    paragraphs = []
    for para in re.split(r"\n\s*\n", plain(_clean_body(body))):
        para = re.sub(r"\s+", " ", para).strip()
        for passage in used:
            para = re.sub(r"\s+", " ", para.replace(re.sub(r"\s+", " ", passage).strip(), "")).strip()
        if para.endswith(":"):  # annonce d'une citation en encadré, retirée plus haut
            para = re.sub(r"(?:^|(?<=[.!?\"”»]))\s*[^.!?]*:$", "", para).strip()
        if len(para) < 40 or para.startswith(("*", "#", "|", "!")):
            continue
        if paragraphs and sum(map(len, paragraphs)) + len(para) > limit:
            break
        paragraphs.append(_trim(para, limit))
    return "\n\n".join(paragraphs)


# --------------------------------------------------------------------------- pages


async def _wikitext(src: Sources, lang: str, title: str) -> tuple[str, str] | None:
    data = await src._wiki_json(f"https://{lang}.wikipedia.org/w/api.php", {
        "action": "parse", "page": title, "prop": "wikitext", "redirects": 1, "format": "json",
        "formatversion": 2,
    })
    parsed = (data or {}).get("parse") or {}
    return (parsed.get("title") or title, parsed["wikitext"]) if parsed.get("wikitext") else None


def _is_album_page(text: str, artist: str) -> bool:
    infobox = re.search(r"\{\{\s*infobox album(.*?)\n\}\}", text, re.S | re.I)
    if not infobox:
        return False
    artist_line = re.search(r"\|\s*artist\s*=\s*(.+)", infobox.group(1))
    return bool(artist_line) and fold(artist) in fold(plain(artist_line.group(1)))


async def _search_en(src: Sources, title: str, artist: str) -> tuple[str, str] | None:
    """Article anglais de l'album quand MusicBrainz ne le donne pas : recherche, puis contrôle de l'infobox."""
    data = await src._wiki_json("https://en.wikipedia.org/w/api.php", {
        "action": "query", "list": "search", "srsearch": f"{title} {artist} album", "srlimit": 4,
        "format": "json", "formatversion": 2,
    })
    for hit in ((data or {}).get("query") or {}).get("search") or []:
        name = hit.get("title") or ""
        if not fold(name).startswith(fold(title)):
            continue
        page = await _wikitext(src, "en", name)
        if page and _is_album_page(page[1], artist):
            return page
    return None


def _url(lang: str, title: str) -> str:
    return f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"


async def reception(src: Sources, story: AlbumStory) -> Reception | None:
    """Notes des médias, critiques mises en avant et synthèse de l'accueil (None si Wikipedia n'en dit rien)."""
    try:
        links = story.mb.wikipedia if story.mb else []
        en_link = wikipedia_page([u for u in links if ".wikipedia.org" in u and "//en." in u], prefer="en")
        fr_link = wikipedia_page([u for u in links if "//fr." in u], prefer="fr")
        en = await _wikitext(src, "en", en_link[1]) if en_link else await _search_en(src, story.title, story.artist)
        fr = await _wikitext(src, "fr", fr_link[1]) if fr_link else None

        rated, aggregate, reviews, text, lang = [], None, [], "", "en"
        used_en = used_fr = False
        if en:
            rated, aggregate = ratings(en[1])
            used_en = bool(rated)
            body = reception_section(en[1], "en")
            if body is not None:
                reviews, used = highlights(body, ref_definitions(en[1]), rated)
                text = summary(body, used)
                used_en = used_en or bool(reviews or text)
        fr_body = reception_section(fr[1], "fr") if fr else None
        reviews_lang = "en"
        if fr and fr_body and (not reviews or not text):
            if not reviews:
                reviews, used = highlights(fr_body, ref_definitions(fr[1]), rated)
                reviews_lang = "fr"
            if not text:
                text, lang = summary(fr_body, used if reviews_lang == "fr" else []), "fr"
            used_fr = bool(reviews or text)
        if not (rated or reviews or text):
            return None

        if reviews_lang == "en":
            for review in reviews:
                review.excerpt_fr = await src.french(review.excerpt)
        summary_fr = await src.french(text) if text and lang == "en" else None
        sources = ([MbLink(label=f"Wikipedia (fr) : {fr[0]}", url=_url("fr", fr[0]))] if used_fr else []) + \
                  ([MbLink(label=f"Wikipedia (en) : {en[0]}", url=_url("en", en[0]))] if used_en else [])
        return Reception(
            ratings=rated[:10], aggregate=aggregate, highlights=reviews, summary=text, summary_fr=summary_fr,
            lang=lang, sources=sources,
        )
    except Exception:  # noqa: BLE001 - complément : la fiche reste affichée sans lui
        log.exception("Accueil critique impossible pour %s — %s", story.artist, story.title)
        return None

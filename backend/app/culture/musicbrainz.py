"""MusicBrainz dans l'onglet Culture : ce que Discogs dit mal ou ne dit pas.

- Album : première sortie, studios et dates des sessions, qui joue de quoi sur quelles pistes,
  compositeurs, reprises et samples, genres et note de la communauté, listes de référence,
  liens officiels et article Wikipedia (via Wikidata).
- Artiste : origine, naissance ou formation, membres avec leurs périodes et leurs instruments.
- Label : fondation, pays, code LC, fondateurs.

L'album est retrouvé par son lien Spotify, puis par sa fiche Discogs (MusicBrainz relie les trois),
et seulement en dernier recours par une recherche titre + artiste. Les textes anglais (annotations,
descriptions, instruments inconnus du dictionnaire) passent par la traduction de l'onglet Culture.
API : https://musicbrainz.org/doc/MusicBrainz_API (gratuit, 1 requête par seconde).
"""

import logging
import re
from urllib.parse import urlparse

from app.culture.markup import clean_name, join_fr
from app.culture.models import MbAlbum, MbArtist, MbLabel, MbLink, MbMember, MbPlayer, MbSession, MbTrack, Wiki
from app.culture.sources import Sources
from app.discogs.models import DiscogsMatch
from app.spotify.normalize import LibraryAlbum, artist_key, clean_title, fold, similarity

log = logging.getLogger("waxmatch.culture")

MB_SITE = "https://musicbrainz.org"
SPOTIFY_ID = re.compile(r"^[A-Za-z0-9]{22}$")
ALBUM_INC = "recordings+release-groups+artist-credits+artist-rels+place-rels+recording-rels+work-rels+recording-level-rels+work-level-rels"

# --------------------------------------------------------------------------- vocabulaire

MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
          "novembre", "décembre"]

COUNTRIES = {
    "US": "États-Unis", "GB": "Royaume-Uni", "FR": "France", "BE": "Belgique", "DE": "Allemagne",
    "NL": "Pays-Bas", "IT": "Italie", "ES": "Espagne", "PT": "Portugal", "CH": "Suisse", "AT": "Autriche",
    "IE": "Irlande", "SE": "Suède", "NO": "Norvège", "DK": "Danemark", "FI": "Finlande", "IS": "Islande",
    "PL": "Pologne", "CZ": "Tchéquie", "HU": "Hongrie", "GR": "Grèce", "RU": "Russie", "UA": "Ukraine",
    "TR": "Turquie", "CA": "Canada", "MX": "Mexique", "BR": "Brésil", "AR": "Argentine", "CU": "Cuba",
    "JM": "Jamaïque", "CO": "Colombie", "CL": "Chili", "JP": "Japon", "KR": "Corée du Sud", "CN": "Chine",
    "IN": "Inde", "AU": "Australie", "NZ": "Nouvelle-Zélande", "ZA": "Afrique du Sud", "NG": "Nigeria",
    "ML": "Mali", "SN": "Sénégal", "CI": "Côte d'Ivoire", "CM": "Cameroun", "CD": "RD Congo", "GH": "Ghana",
    "ET": "Éthiopie", "MA": "Maroc", "DZ": "Algérie", "TN": "Tunisie", "EG": "Égypte", "IL": "Israël",
    "LU": "Luxembourg", "XW": "Monde", "XE": "Europe",
}

INSTRUMENTS = {
    "piano": "piano", "electric piano": "piano électrique", "fender rhodes": "piano Rhodes",
    "rhodes piano": "piano Rhodes", "keyboard": "claviers", "keyboards": "claviers", "organ": "orgue",
    "hammond organ": "orgue Hammond", "synthesizer": "synthétiseur", "moog": "Moog", "mellotron": "Mellotron",
    "clavinet": "clavinet", "harpsichord": "clavecin", "celesta": "célesta", "guitar": "guitare",
    "electric guitar": "guitare électrique", "acoustic guitar": "guitare acoustique",
    "rhythm guitar": "guitare rythmique", "lead guitar": "guitare solo", "slide guitar": "guitare slide",
    "steel guitar": "steel guitar", "pedal steel guitar": "pedal steel", "twelve-string guitar": "guitare 12 cordes",
    "bass": "basse", "bass guitar": "basse", "electric bass guitar": "basse électrique",
    "fretless bass": "basse fretless", "double bass": "contrebasse", "drums (drum set)": "batterie",
    "drums": "batterie", "drum set": "batterie", "percussion": "percussions", "drum machine": "boîte à rythmes",
    "congas": "congas", "bongos": "bongos", "tambourine": "tambourin", "timpani": "timbales",
    "cymbal": "cymbales", "shaker": "shaker", "handclaps": "claquements de mains", "vibraphone": "vibraphone",
    "marimba": "marimba", "xylophone": "xylophone", "glockenspiel": "glockenspiel", "trumpet": "trompette",
    "flugelhorn": "bugle", "cornet": "cornet", "trombone": "trombone", "bass trombone": "trombone basse",
    "tuba": "tuba", "horn": "cor", "french horn": "cor", "brass": "cuivres", "saxophone": "saxophone",
    "alto saxophone": "saxophone alto", "tenor saxophone": "saxophone ténor",
    "baritone saxophone": "saxophone baryton", "soprano saxophone": "saxophone soprano",
    "clarinet": "clarinette", "bass clarinet": "clarinette basse", "flute": "flûte", "alto flute": "flûte alto",
    "piccolo": "piccolo", "oboe": "hautbois", "english horn": "cor anglais", "bassoon": "basson",
    "woodwind": "bois", "strings": "cordes", "violin": "violon", "viola": "alto", "cello": "violoncelle",
    "harp": "harpe", "harmonica": "harmonica", "accordion": "accordéon", "bandoneon": "bandonéon",
    "banjo": "banjo", "mandolin": "mandoline", "ukulele": "ukulélé", "sitar": "sitar", "tabla": "tabla",
    "kora": "kora", "balafon": "balafon", "djembe": "djembé", "oud": "oud", "theremin": "thérémine",
    "sampler": "échantillonneur", "turntables": "platines", "turntable": "platines", "programming": "programmation",
    "whistle": "sifflet", "recorder": "flûte à bec", "steelpan": "steelpan", "bells": "cloches",
    "lead vocals": "chant principal", "background vocals": "chœurs", "choir vocals": "chœur",
    "spoken vocals": "voix parlée", "other vocals": "voix", "vocals": "chant", "rap": "rap",
    "solo": "solo", "guest": "invité",
}

ROLE_WORDS = {"vocal": "chant", "instrument": "instruments", "performer": "interprète",
              "performing orchestra": "orchestre", "conductor": "direction", "chorus master": "chef de chœur",
              "concertmaster": "premier violon"}
PLAY_TYPES = set(ROLE_WORDS)
SKIP_ATTRIBUTES = {"additional", "guest", "solo", "original", "founder", "minor", "partial", "instrumental"}

STEPS = {"recorded at": "Enregistrement", "mixed at": "Mixage", "mastered at": "Mastering",
         "engineered at": "Prise de son", "edited at": "Montage", "remixed at": "Remix",
         "produced at": "Production", "arranged at": "Arrangements", "recorded in": "Enregistrement"}
STEP_ORDER = ["Enregistrement", "Prise de son", "Production", "Arrangements", "Montage", "Mixage", "Remix",
              "Mastering"]

WRITER_TYPES = {"composer", "lyricist", "writer", "librettist"}

PRIMARY_TYPES = {"Album": "Album", "Single": "Single", "EP": "EP", "Broadcast": "Émission", "Other": None}
SECONDARY_TYPES = {"Compilation": "compilation", "Soundtrack": "bande originale", "Live": "live",
                   "Remix": "remixes", "DJ-mix": "DJ mix", "Mixtape/Street": "mixtape", "Demo": "démo",
                   "Spokenword": "texte lu", "Interview": "entretien", "Audiobook": "livre audio",
                   "Audio drama": "fiction audio", "Field recording": "enregistrement de terrain"}

ARTIST_TYPES = {"Person": "Personne", "Group": "Groupe", "Orchestra": "Orchestre", "Choir": "Chœur",
                "Character": "Personnage"}
LABEL_TYPES = {"Original Production": "Maison de disques", "Bootleg Production": "Label pirate",
               "Reissue Production": "Label de rééditions", "Production": "Label de production",
               "Distributor": "Distributeur", "Holding": "Groupe (holding)",
               "Rights Society": "Société de gestion des droits", "Imprint": "Marque (imprint)",
               "Manufacturer": "Fabricant"}

LINK_TYPES = {"official homepage": "Site officiel", "official site": "Site officiel", "bandcamp": "Bandcamp", "soundcloud": "SoundCloud",
              "youtube": "YouTube", "allmusic": "AllMusic", "last.fm": "Last.fm", "lyrics": "Paroles",
              "secondhandsongs": "SecondHandSongs", "setlistfm": "Setlist.fm", "songkick": "Songkick",
              "IMDb": "IMDb", "wikipedia": "Wikipedia", "review": "Critique", "blog": "Blog",
              "biography": "Biographie"}
HOSTS = {"youtube.com": "YouTube", "bandcamp.com": "Bandcamp", "soundcloud.com": "SoundCloud",
         "instagram.com": "Instagram", "twitter.com": "X (Twitter)", "x.com": "X (Twitter)",
         "facebook.com": "Facebook", "open.spotify.com": "Spotify", "music.apple.com": "Apple Music",
         "deezer.com": "Deezer", "tidal.com": "Tidal", "allmusic.com": "AllMusic",
         "rateyourmusic.com": "Rate Your Music", "last.fm": "Last.fm", "genius.com": "Genius",
         "imdb.com": "IMDb", "pitchfork.com": "Pitchfork", "tiktok.com": "TikTok", "threads.net": "Threads",
         "bsky.app": "Bluesky", "vimeo.com": "Vimeo", "qobuz.com": "Qobuz"}
SKIP_HOSTS = ("discogs.com", "musicbrainz.org", "wikidata.org")
SKIP_LINK_TYPES = {"other databases", "purchase for download", "purchase for mail-order", "get the music",
                   "download for free", "VIAF", "image", "IMDb samples", "crowdfunding", "patronage", "geonames",
                   "vgmdb", "discography entry", "BBC Music page", "license", "crowdsourcing"}


# --------------------------------------------------------------------------- dates et textes


def fr_date(value: str | None) -> str | None:
    """ "1959-03-02" -> "2 mars 1959", "1959-03" -> "mars 1959", "1959" -> "1959"."""
    if not value:
        return None
    parts = value.split("-")
    try:
        if len(parts) == 1 or not parts[1]:
            return parts[0]
        month = MONTHS[int(parts[1]) - 1]
        if len(parts) == 2 or not parts[2]:
            return f"{month} {parts[0]}"
        day = int(parts[2])
        return f"{'1er' if day == 1 else day} {month} {parts[0]}"
    except (ValueError, IndexError):
        return value


def when(value: str | None) -> str | None:
    """Date précédée de la bonne préposition : « le 2 mars 1959 », « en mars 1959 », « en 1959 »."""
    text = fr_date(value)
    if not text:
        return None
    return f"le {text}" if value.count("-") == 2 else f"en {text}"


def date_range(begin: str | None, end: str | None) -> str | None:
    if begin and end and begin != end:
        return f"{fr_date(begin)} – {fr_date(end)}"
    return fr_date(begin or end)


def period(begin: str | None, end: str | None, ended: bool = False) -> str | None:
    b, e = (begin or "")[:4], (end or "")[:4]
    if b and e:
        return b if b == e else f"{b} – {e}"
    if b:
        return f"{b} – …" if ended else f"depuis {b}"
    if e:
        return f"jusqu'en {e}"
    return None


_WIKI_LINK = re.compile(r"\[(https?://[^\]|]+)\|([^\]]+)\]")
_BARE_LINK = re.compile(r"\[(https?://[^\]]+)\]")


def clean_annotation(text: str | None, limit: int = 3000) -> str:
    """Annotation MusicBrainz (syntaxe wiki) en texte simple."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n")
    text = _WIKI_LINK.sub(r"\2", text)
    text = _BARE_LINK.sub(r"\1", text)
    text = re.sub(r"'{2,}", "", text)
    text = re.sub(r"^=+\s*(.*?)\s*=+\s*$", r"## \1", text, flags=re.MULTILINE)
    text = re.sub(r"^[ \t]*\*+\s*", "• ", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text


def mb_name(value: str | None) -> str:
    """Nom MusicBrainz comparable à Discogs et Spotify (traits d'union typographiques remplacés)."""
    return clean_name((value or "").replace("\u2010", "-").replace("\u2011", "-").replace("\u2019", "'"))


def credit_name(credits: list[dict] | None) -> str:
    """ "Miles Davis", ou "Daft Punk feat. Romanthony" (crédit d'artiste MusicBrainz)."""
    return mb_name("".join(f"{c.get('name') or (c.get('artist') or {}).get('name', '')}{c.get('joinphrase', '')}"
                           for c in credits or []).strip())


def place_where(place: dict) -> str | None:
    area = (place.get("area") or {}).get("name")
    return area if area and fold(area) not in fold(place.get("name") or "") else None


def length(ms) -> str:
    if not ms:
        return ""
    seconds = round(int(ms) / 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"


async def translate_terms(src: Sources, terms: list[str]) -> dict[str, str]:
    """Termes anglais (instruments…) -> français : dictionnaire, puis la traduction en un seul envoi."""
    out = {t: INSTRUMENTS[t.lower()] for t in terms if t.lower() in INSTRUMENTS}
    unknown = sorted({t for t in terms if t.lower() not in INSTRUMENTS})
    if unknown:
        translated = await src.french("\n".join(unknown))
        lines = [line.strip() for line in (translated or "").splitlines() if line.strip()]
        if len(lines) == len(unknown):
            out.update(zip(unknown, lines))
    return {t: out.get(t, t) for t in terms}


def links_from(relations: list[dict] | None) -> tuple[list[MbLink], list[str], str | None]:
    """(liens affichés, liens Wikipedia, identifiant Wikidata) à partir des relations « url »."""
    links, wiki, qid, seen = [], [], None, set()
    for rel in relations or []:
        if rel.get("target-type") != "url" or rel.get("ended"):
            continue
        url = ((rel.get("url") or {}).get("resource") or "").strip()
        if not url:
            continue
        host = (urlparse(url).hostname or "").removeprefix("www.").removeprefix("m.")
        if host.endswith("wikidata.org"):
            qid = url.rstrip("/").rsplit("/", 1)[-1]
            continue
        if host.endswith("wikipedia.org"):
            wiki.append(url)
            continue
        if any(host.endswith(h) for h in SKIP_HOSTS):
            continue
        kind = rel.get("type") or ""
        if kind in SKIP_LINK_TYPES:
            continue
        service = next((v for k, v in HOSTS.items() if host == k or host.endswith("." + k)), None)
        label = LINK_TYPES.get(kind) or service
        if label is None:
            continue  # site inconnu (agrégateurs, bases de données) : bruit plus qu'information
        if kind == "review":
            label = f"Critique ({service or host})"
        if label in seen:
            continue  # un lien par service (plusieurs pages Deezer ou sites de paroles : le premier suffit)
        seen.add(label)
        links.append(MbLink(label=label, url=url))
    links.sort(key=lambda link: link.label != "Site officiel")
    return links[:10], wiki, qid


async def wiki_from(src: Sources, wiki_links: list[str], qid: str | None) -> Wiki | None:
    links = list(wiki_links)
    if qid:
        links = await src.wikidata_links(qid) + links
    return await src.wikipedia(links) if links else None


# --------------------------------------------------------------------------- album


def _quote(value: str) -> str:
    return '"' + value.replace("\\", " ").replace('"', " ") + '"'


async def _url_targets(src: Sources, resource: str, inc: str, key: str) -> list[dict]:
    data = await src.mb_get("/url", {"resource": resource, "inc": inc})
    return [rel[key] for rel in (data or {}).get("relations") or [] if rel.get(key)]


async def find_album(src: Sources, album: LibraryAlbum, match: DiscogsMatch | None) -> tuple[str | None, str | None]:
    """(release-group, release) MusicBrainz de l'album : lien Spotify, fiche Discogs, puis recherche."""
    if SPOTIFY_ID.match(album.spotify_id or ""):
        for spotify_id in (album.spotify_id, *album.duplicates):
            releases = await _url_targets(src, f"https://open.spotify.com/album/{spotify_id}", "release-rels", "release")
            if releases:
                return None, releases[0]["id"]
    if match and match.found and match.id:
        if match.kind == "master":
            groups = await _url_targets(src, f"https://www.discogs.com/master/{match.id}", "release-group-rels",
                                        "release_group")
            if groups:
                return groups[0]["id"], None
        else:
            releases = await _url_targets(src, f"https://www.discogs.com/release/{match.id}", "release-rels", "release")
            if releases:
                return None, releases[0]["id"]
    query = f"releasegroup:{_quote(album.title_clean)} AND artist:{_quote(album.primary_artist)}"
    data = await src.mb_get("/release-group", {"query": query, "limit": 5})
    best, best_score = None, 0.0
    for rg in (data or {}).get("release-groups") or []:
        title_score = similarity(fold(clean_title(rg.get("title") or "")), fold(album.title_clean))
        artist_score = similarity(artist_key(credit_name(rg.get("artist-credit"))), artist_key(album.primary_artist))
        score = min(title_score, artist_score) + (5 if rg.get("primary-type") == "Album" else 0)
        if int(rg.get("score") or 0) >= 85 and min(title_score, artist_score) >= 85 and score > best_score:
            best, best_score = rg["id"], score
    return best, None


async def _original_release(src: Sources, rg_id: str) -> str | None:
    """Première édition officielle d'un album (ses sessions sont celles de l'enregistrement d'origine)."""
    data = await src.mb_get("/release", {"release-group": rg_id, "status": "official", "limit": 100})
    releases = [r for r in (data or {}).get("releases") or [] if r.get("id")]
    if not releases:
        return None
    return min(releases, key=lambda r: r.get("date") or "9999")["id"]


def _sessions(release: dict) -> tuple[list[MbSession], str | None]:
    """Lieux et dates des sessions, et la période d'enregistrement toutes sessions confondues."""
    places: dict[tuple[str, str], dict] = {}
    dates: list[str] = []

    def take(rel: dict) -> None:
        # Dates des studios et des musiciens seulement (pas celles des remixes ou DJ mixes qui citent l'album).
        if rel.get("target-type") in ("place", "artist"):
            dates.extend(d for d in (rel.get("begin"), rel.get("end")) if d)
        if rel.get("target-type") != "place" or not rel.get("place"):
            return
        step = STEPS.get(rel.get("type") or "", (rel.get("type") or "").capitalize())
        place = rel["place"]
        entry = places.setdefault((step, place.get("id") or place.get("name")),
                                  {"step": step, "place": place, "ranges": []})
        if rel.get("begin") or rel.get("end"):
            entry["ranges"].append((rel.get("begin"), rel.get("end")))

    for rel in release.get("relations") or []:
        take(rel)
    for medium in release.get("media") or []:
        for track in medium.get("tracks") or []:
            for rel in (track.get("recording") or {}).get("relations") or []:
                take(rel)

    sessions = []
    for entry in places.values():
        ranges = sorted(set(entry["ranges"]), key=lambda r: r[0] or r[1] or "")
        text = ", ".join(filter(None, (date_range(b, e) for b, e in ranges[:4])))
        sessions.append(MbSession(step=entry["step"], place=mb_name(entry["place"].get("name")),
                                  area=place_where(entry["place"]), dates=text or None))
    sessions.sort(key=lambda s: STEP_ORDER.index(s.step) if s.step in STEP_ORDER else len(STEP_ORDER))
    dates.sort()
    return sessions[:8], date_range(dates[0], dates[-1]) if dates else None


def _positions(release: dict) -> list[tuple[str, dict]]:
    """(position affichée, piste) : « A1 », « 3 », ou « 2-3 » sur un album en plusieurs disques."""
    media = release.get("media") or []
    raw = [(m.get("position"), t.get("number") or str(t.get("position") or ""), t)
           for m in media for t in m.get("tracks") or []]
    numbers = [n for _, n, _ in raw]
    unique = len(set(numbers)) == len(numbers)
    return [(n if unique else f"{mp}-{n}", t) for mp, n, t in raw]


async def _players_and_tracks(src: Sources, index, release: dict) -> tuple[list[MbPlayer], list[MbTrack]]:
    players: dict[str, dict] = {}
    tracks: list[MbTrack] = []
    positions = _positions(release)

    def play(rel: dict, position: str | None) -> None:
        kind = rel.get("type") or ""
        artist = rel.get("artist")
        if kind not in PLAY_TYPES or not artist:
            return
        entry = players.setdefault(artist.get("id") or artist.get("name"),
                                   {"name": mb_name(artist.get("name")), "terms": [], "tracks": set(), "all": False})
        terms = [a for a in rel.get("attributes") or [] if a not in SKIP_ATTRIBUTES]
        for term in terms or [ROLE_WORDS[kind]]:
            if term not in entry["terms"]:
                entry["terms"].append(term)
        if position is None:
            entry["all"] = True
        else:
            entry["tracks"].add(position)

    for rel in release.get("relations") or []:
        play(rel, None)
    for position, track in positions:
        recording = track.get("recording") or {}
        writers, cover, samples, sampled_by = [], False, [], []
        for rel in recording.get("relations") or []:
            play(rel, position)
            if rel.get("target-type") == "work" and rel.get("work"):
                cover = cover or "cover" in (rel.get("attributes") or [])
                for wrel in rel["work"].get("relations") or []:
                    if wrel.get("type") in WRITER_TYPES and wrel.get("artist"):
                        writers.append(mb_name(wrel["artist"].get("name")))
            if rel.get("type") == "samples material" and rel.get("recording"):
                target = rel["recording"]
                who = credit_name(target.get("artist-credit"))
                text = f"{who} — {target.get('title')}" if who else target.get("title") or ""
                if rel.get("direction") == "forward":  # ce morceau échantillonne `target`
                    samples.append(text)
                elif who and any(index.artist_albums(mb_name(c.get("name"))) for c in target.get("artist-credit") or []):
                    # Repris en sample par un artiste de ta bibliothèque (les autres sont surtout des mashups).
                    sampled_by.append(text)
        tracks.append(MbTrack(position=position, title=track.get("title") or recording.get("title") or "",
                              length=length(track.get("length") or recording.get("length")),
                              writers=list(dict.fromkeys(writers)), cover=cover,
                              samples=list(dict.fromkeys(s for s in samples if s)),
                              sampled_by=list(dict.fromkeys(sampled_by))[:4]))

    terms = await translate_terms(src, sorted({t for p in players.values() for t in p["terms"]}))
    every = {p for p, _ in positions}
    out = []
    for p in players.values():
        whole = p["all"] or (every and p["tracks"] >= every)
        order = [pos for pos, _ in positions if pos in p["tracks"]]
        out.append(MbPlayer(name=p["name"], instruments=list(dict.fromkeys(terms[t] for t in p["terms"])),
                            tracks=[] if whole else order, in_library=len(index.artist_albums(p["name"]))))
    out.sort(key=lambda p: (bool(p.tracks), -len(p.tracks)))
    return out[:30], tracks


async def album(src: Sources, index, lib_album: LibraryAlbum, match: DiscogsMatch | None) -> MbAlbum | None:
    """Fiche MusicBrainz d'un album, ou None s'il est introuvable (ou MusicBrainz injoignable)."""
    if not src.musicbrainz:
        return None
    try:
        rg_id, release_id = await find_album(src, lib_album, match)
        release = None
        if release_id:
            release = await src.mb_get(f"/release/{release_id}", {"inc": ALBUM_INC})
            rg_id = rg_id or ((release or {}).get("release-group") or {}).get("id")
        if not rg_id:
            return None
        rg = await src.mb_get(f"/release-group/{rg_id}", {"inc": "genres+ratings+url-rels+series-rels+annotation"})
        rg = rg or ((release or {}).get("release-group")) or {}  # service surchargé : l'essentiel vient de l'édition
        if release is None:
            release_id = await _original_release(src, rg_id)
            release = await src.mb_get(f"/release/{release_id}", {"inc": ALBUM_INC}) if release_id else None
        release = release or {}

        primary = PRIMARY_TYPES.get(rg.get("primary-type") or "", rg.get("primary-type"))
        secondary = [SECONDARY_TYPES.get(t, t.lower()) for t in rg.get("secondary-types") or []]
        kind = " ".join(filter(None, [primary or ("Disque" if secondary else None), *secondary])) or None
        rating = rg.get("rating") or {}
        lists = []
        for rel in rg.get("relations") or []:
            if rel.get("target-type") == "series" and rel.get("series"):
                number = (rel.get("attribute-values") or {}).get("number")
                lists.append(f"{rel['series'].get('name')}{f' (n° {number})' if number else ''}")
        links, wiki_links, qid = links_from(rg.get("relations"))
        wikipedia = (await src.wikidata_links(qid) if qid else []) + wiki_links
        sessions, recorded = _sessions(release)
        players, tracks = await _players_and_tracks(src, index, release)
        annotation = clean_annotation(rg.get("annotation") or release.get("annotation"))
        return MbAlbum(
            mbid=rg_id, url=f"{MB_SITE}/release-group/{rg_id}",
            first_release=fr_date(rg.get("first-release-date")), kind=kind,
            genres=[g["name"] for g in sorted(rg.get("genres") or [], key=lambda g: -int(g.get("count") or 0))][:6],
            rating=rating.get("value"), votes=int(rating.get("votes-count") or 0), lists=lists[:8],
            recorded=recorded, sessions=sessions, players=players,
            tracks=tracks if any(t.writers or t.cover or t.samples or t.sampled_by for t in tracks) else [],
            links=links, wiki=await src.wikipedia(wikipedia) if wikipedia else None, wikipedia=wikipedia,
            annotation=annotation, annotation_fr=await src.french(annotation),
        )
    except Exception:  # noqa: BLE001 - MusicBrainz est un complément : la fiche reste affichée sans lui
        log.exception("Fiche MusicBrainz impossible pour %s — %s", lib_album.primary_artist, lib_album.title_clean)
        return None


def sessions_sentence(sessions: list[MbSession]) -> str | None:
    """ « Enregistré au Van Gelder Studio (Englewood Cliffs), 2 mars 1959 – 22 avril 1959. Mixé à … »."""
    verbs = {"Enregistrement": "Enregistré à", "Mixage": "Mixé à", "Mastering": "Masterisé à"}
    parts = []
    for step, verb in verbs.items():
        places = [s for s in sessions if s.step == step]
        if not places:
            continue
        names = [f"{s.place}{f' ({s.area})' if s.area else ''}{f', {s.dates}' if s.dates else ''}" for s in places[:3]]
        parts.append(f"{verb} {join_fr(names)}.")
    return " ".join(parts) or None


# --------------------------------------------------------------------------- artiste


async def _find_by_discogs(src: Sources, kind: str, discogs_id: int, name: str) -> str | None:
    targets = await _url_targets(src, f"https://www.discogs.com/{kind}/{discogs_id}", f"{kind}-rels", kind)
    if targets:
        return next((t["id"] for t in targets if fold(t.get("name") or "") == fold(name)), targets[0]["id"])
    data = await src.mb_get(f"/{kind}", {"query": f"{kind}:{_quote(name)}", "limit": 5})
    hits = [h for h in (data or {}).get(f"{kind}s") or [] if fold(h.get("name") or "") == fold(name)]
    # Homonymes (plusieurs fiches au même nom) : sans lien Discogs, on ne devine pas.
    if len(hits) == 1 and int(hits[0].get("score") or 0) >= 95:
        return hits[0]["id"]
    return None


def _merge_members(rels: list[dict], terms: dict[str, str], known: dict[str, int], index) -> list[MbMember]:
    """Une ligne par personne (ou groupe) : périodes successives et instruments réunis."""
    grouped: dict[str, MbMember] = {}
    first: dict[str, str] = {}  # début le plus ancien, pour l'ordre d'arrivée
    for rel in rels:
        target = rel.get("artist") or {}
        key = target.get("id") or target.get("name")
        attrs = rel.get("attributes") or []
        name = mb_name(target.get("name"))
        member = grouped.get(key)
        if member is None:
            member = grouped[key] = MbMember(name=name, mbid=target.get("id") or "", active=False,
                                             discogs_id=known.get(fold(name)),
                                             in_library=len(index.artist_albums(name)))
        span = period(rel.get("begin"), rel.get("end"), bool(rel.get("ended")))
        if span:
            member.period = f"{member.period}, {span}" if member.period else span
        member.active = member.active or not rel.get("ended")
        member.original = member.original or "original" in attrs or "founder" in attrs
        for a in attrs:
            if a not in SKIP_ATTRIBUTES and terms.get(a, a) not in member.instruments:
                member.instruments.append(terms.get(a, a))
        first[key] = min(first.get(key, "9999"), rel.get("begin") or "9999")
    return sorted(grouped.values(), key=lambda m: (not m.original, first.get(m.mbid or m.name, "9999"), m.name))


def _origin(data: dict) -> str | None:
    """ « France », ou « Alton (États-Unis) » quand MusicBrainz donne une ville."""
    code = data.get("country") or ""
    country = COUNTRIES.get(code)
    area = data.get("area") or {}
    is_country = bool(area.get("iso-3166-1-codes")) or area.get("type") == "Country"
    if is_country:
        return COUNTRIES.get((area.get("iso-3166-1-codes") or [code])[0]) or country or area.get("name")
    if area.get("name") and country:
        return f"{area['name']} ({country})"
    return country or area.get("name")


async def artist(src: Sources, index, discogs_id: int, name: str,
                 members: list, groups: list) -> tuple[MbArtist | None, Wiki | None]:
    """Fiche MusicBrainz d'un artiste retrouvé par sa fiche Discogs (et Wikipedia via Wikidata)."""
    if not src.musicbrainz:
        return None, None
    try:
        mbid = await _find_by_discogs(src, "artist", discogs_id, name)
        if not mbid:
            return None, None
        data = await src.mb_get(f"/artist/{mbid}", {"inc": "url-rels+artist-rels+genres+annotation"})
        if not data:
            return None, None
        kind = data.get("type")
        life = data.get("life-span") or {}
        facts = []
        origin = _origin(data)
        if origin:
            facts.append(f"Origine : {origin}")
        begin_area = (data.get("begin-area") or {}).get("name")
        end_area = (data.get("end-area") or {}).get("name")
        if kind == "Person":
            gender = data.get("gender")
            born, died = ("Née", "Morte") if gender == "Female" else ("Né", "Mort") if gender == "Male" else (None, None)
            if life.get("begin") or begin_area:
                facts.append(" ".join(filter(None, [born or "Naissance :", when(life.get("begin")),
                                                    f"à {begin_area}" if begin_area else None])))
            if life.get("end") or (life.get("ended") and end_area):
                facts.append(" ".join(filter(None, [died or "Décès :", when(life.get("end")),
                                                    f"à {end_area}" if end_area else None])))
        elif kind in ("Group", "Orchestra", "Choir"):
            verb = "Formé" if kind == "Group" else "Fondé"
            if life.get("begin") or begin_area:
                facts.append(" ".join(filter(None, [verb, when(life.get("begin")),
                                                    f"à {begin_area}" if begin_area else None])))
            if life.get("end"):
                facts.append(f"{'Séparé' if kind == 'Group' else 'Dissous'} {when(life['end'])}")

        rels = [r for r in data.get("relations") or [] if r.get("type") == "member of band" and r.get("artist")]
        member_rels = [r for r in rels if r.get("direction") == "backward"]
        group_rels = [r for r in rels if r.get("direction") == "forward"]
        terms = await translate_terms(src, sorted({a for r in rels for a in r.get("attributes") or []
                                                   if a not in SKIP_ATTRIBUTES}))
        known = {fold(r.name): r.id for r in [*members, *groups] if r.id}
        links, wiki_links, qid = links_from(data.get("relations"))
        disambiguation = (data.get("disambiguation") or "").strip() or None
        annotation = clean_annotation(data.get("annotation"))
        mb = MbArtist(
            mbid=mbid, url=f"{MB_SITE}/artist/{mbid}", kind=ARTIST_TYPES.get(kind or ""),
            disambiguation=disambiguation,
            disambiguation_fr=await src.french(disambiguation) if disambiguation else None,
            facts=facts,
            genres=[g["name"] for g in sorted(data.get("genres") or [], key=lambda g: -int(g.get("count") or 0))][:8],
            members=_merge_members(member_rels, terms, known, index)[:30],
            member_of=_merge_members(group_rels, terms, known, index)[:20],
            links=links, annotation=annotation, annotation_fr=await src.french(annotation),
        )
        return mb, await wiki_from(src, wiki_links, qid)
    except Exception:  # noqa: BLE001
        log.exception("Fiche MusicBrainz impossible pour l'artiste %s", name)
        return None, None


# --------------------------------------------------------------------------- label


async def label(src: Sources, discogs_id: int, name: str) -> tuple[MbLabel | None, Wiki | None]:
    if not src.musicbrainz:
        return None, None
    try:
        mbid = await _find_by_discogs(src, "label", discogs_id, name)
        if not mbid:
            return None, None
        data = await src.mb_get(f"/label/{mbid}", {"inc": "url-rels+artist-rels+label-rels+genres+annotation"})
        if not data:
            return None, None
        life = data.get("life-span") or {}
        facts = [LABEL_TYPES[data["type"]]] if data.get("type") in LABEL_TYPES else []
        origin = _origin(data)
        if origin:
            facts.append(f"Origine : {origin}")
        if life.get("begin"):
            facts.append(f"Fondé {when(life['begin'])}")
        if life.get("end"):
            facts.append(f"Disparu {when(life['end'])}")
        if data.get("label-code"):
            facts.append(f"Code LC {int(data['label-code']):05d}")
        founders, renamed = [], []
        for rel in data.get("relations") or []:
            if rel.get("type") == "label founder" and rel.get("artist"):
                founders.append(mb_name(rel["artist"].get("name")))
            if rel.get("type") == "label rename" and rel.get("label"):
                prefix = "Renommé" if rel.get("direction") == "forward" else "Anciennement"
                renamed.append(f"{prefix} {mb_name(rel['label'].get('name'))}")
        links, wiki_links, qid = links_from(data.get("relations"))
        annotation = clean_annotation(data.get("annotation"))
        mb = MbLabel(
            mbid=mbid, url=f"{MB_SITE}/label/{mbid}", facts=facts + renamed[:2],
            founders=list(dict.fromkeys(founders)),
            genres=[g["name"] for g in sorted(data.get("genres") or [], key=lambda g: -int(g.get("count") or 0))][:8],
            links=links, annotation=annotation, annotation_fr=await src.french(annotation),
        )
        return mb, await wiki_from(src, wiki_links, qid)
    except Exception:  # noqa: BLE001
        log.exception("Fiche MusicBrainz impossible pour le label %s", name)
        return None, None


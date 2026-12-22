"""Construction des fiches Culture : album, artiste, label, et les liens avec ta bibliothèque."""

import asyncio
import re
from collections import defaultdict

from app.culture import musicbrainz, reviews
from app.culture.markup import clean_name, clean_profile, join_fr
from app.culture.models import (
    AlbumStory,
    ArtistCard,
    ArtistStory,
    Connection,
    CreditGroup,
    LabelArtist,
    LabelCard,
    LabelStory,
    Person,
    SearchHit,
    Ref,
    Track,
    Work,
)
from app.culture.sources import Sources
from app.discogs.models import DiscogsMatch
from app.discogs.service import split_discogs_title
from app.spotify.normalize import LibraryAlbum, artist_key, clean_title, fold, match_key

VARIOUS_ID = 194  # « Various » sur Discogs (compilations)
NO_LABEL = ("not on label", "no label", "self-released")

# Catégories de crédits, dans l'ordre de priorité (le premier mot-clé trouvé l'emporte).
CATEGORIES: list[tuple[str, str, tuple[str, ...]]] = [
    ("production", "Production", ("producer", "produced")),
    ("ecriture", "Écriture", ("written", "composed", "lyrics", "music by", "songwriter", "words by", "composer")),
    ("arrangement", "Arrangements et direction", ("arranged", "conductor", "orchestrat", "directed", "leader")),
    ("son", "Son et studio", ("engineer", "mixed", "mastered", "recorded", "lacquer", "remaster", "mix")),
    ("visuel", "Pochette et notes", ("design", "photograph", "artwork", "art direction", "liner notes",
                                     "illustration", "cover", "layout", "painting")),
    ("autres", "Autres", ("management", "legal", "a&r", "coordinator", "other", "copyright", "booking",
                          "executive", "label", "supervised", "thanks", "compiled")),
]
MUSICIANS = ("musiciens", "Musiciens")
EXPLORE_CATEGORIES = ("production", "ecriture", "arrangement")  # personnes dont on suit les autres disques


def split_roles(role: str) -> list[str]:
    """ "Written-By, Arranged By [Horns, Strings]" -> ["Written-By", "Arranged By [Horns, Strings]"]."""
    parts, depth, current = [], 0, ""
    for ch in role:
        depth += (ch == "[") - (ch == "]")
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    parts.append(current)
    return [p.strip() for p in parts if p.strip()]


def role_category(role: str) -> tuple[str, str]:
    low = role.lower()
    if "executive" in low and "producer" in low:
        return "autres", "Autres"
    for key, label, words in CATEGORIES:
        if any(w in low for w in words):
            return key, label
    return MUSICIANS


class LibraryIndex:
    """Ta bibliothèque, indexée par artiste et par album, pour signaler ce que tu as déjà."""

    def __init__(self, albums: list[LibraryAlbum]):
        self.by_artist: dict[str, list[LibraryAlbum]] = defaultdict(list)
        self.by_album: dict[tuple[str, str], LibraryAlbum] = {}
        for album in albums:
            for name in album.artists:
                key = artist_key(name)
                self.by_artist[key].append(album)
                self.by_album[(key, fold(clean_title(album.title)))] = album

    def artist_albums(self, name: str) -> list[LibraryAlbum]:
        return self.by_artist.get(artist_key(clean_name(name)), [])

    def find(self, artist: str, title: str) -> LibraryAlbum | None:
        return self.by_album.get((artist_key(clean_name(artist)), fold(clean_title(title))))

    def ref(self, kind: str, id_: int | None, name: str, active: bool | None = None) -> Ref:
        name = clean_name(name)
        return Ref(kind=kind, id=id_, name=name, active=active,
                   in_library=len(self.artist_albums(name)) if kind == "artist" else 0)

    def work(self, artist: str, title: str, year=None, role=None, url=None, artist_id=None) -> Work:
        artist, title = clean_name(artist), (title or "").strip()
        album = self.find(artist, title)
        fiche = _FICHE_URL.search(url or "")
        return Work(
            fiche=f"{fiche.group(1)[0]}{fiche.group(2)}" if fiche else None,
            artist=artist, title=title, year=int(year) if str(year or "").isdigit() and int(year) > 0 else None,
            role=role, discogs_url=url, artist_id=artist_id,
            in_library=album is not None, artist_in_library=bool(self.artist_albums(artist)),
            spotify_id=album.spotify_id if album else None,
        )


_FICHE_URL = re.compile(r"discogs\.com/(master|release)/(\d+)")
FICHE = re.compile(r"^([mr])(\d+)$")  # identifiant d'une fiche Discogs dans les adresses du site


def _discogs_url(kind: str, id_: int | None) -> str | None:
    return f"https://www.discogs.com/{kind}/{id_}" if id_ else None


# --------------------------------------------------------------------------- fiches artiste et label


async def artist_card(src: Sources, index: LibraryIndex, artist_id: int, with_wiki: bool = True,
                      with_mb: bool = False) -> ArtistCard | None:
    """Fiche Discogs d'un artiste ; `with_mb` y ajoute MusicBrainz (fiche artiste seulement : 2 à 3 requêtes)."""
    data = await src.discogs_get(f"/artists/{artist_id}")
    if not data:
        return None
    links = [u for u in data.get("urls") or [] if isinstance(u, str)]
    card = ArtistCard(
        id=artist_id,
        name=clean_name(data.get("name")),
        real_name=data.get("realname") or None,
        profile=(profile := clean_profile(data.get("profile"), 4000)),
        profile_fr=await src.french(profile),
        wiki=await src.wikipedia(links) if with_wiki else None,
        members=[index.ref("artist", m.get("id"), m.get("name"), m.get("active")) for m in data.get("members") or []],
        groups=[index.ref("artist", g.get("id"), g.get("name"), g.get("active")) for g in data.get("groups") or []],
        aliases=[index.ref("artist", a.get("id"), a.get("name")) for a in data.get("aliases") or []][:8],
        links=links[:12],
        discogs_url=data.get("uri") or _discogs_url("artist", artist_id),
        image_url=next((i.get("uri") for i in data.get("images") or [] if i.get("uri")), None),
    )
    if with_mb:
        card.mb, wiki = await musicbrainz.artist(src, index, artist_id, card.name, card.members, card.groups)
        card.wiki = card.wiki or wiki
    return card


async def label_artists(src: Sources, index: LibraryIndex, label_name: str, exclude: str = "") -> list[LabelArtist]:
    """Artistes phares d'un label : ses disques les plus recherchés sur Discogs, regroupés par artiste."""
    data = await src.discogs_get("/database/search", {"type": "master", "label": label_name, "per_page": 100})
    grouped: dict[str, LabelArtist] = {}
    for result in (data or {}).get("results", []):
        labels = [fold(clean_name(l)) for l in result.get("label") or []]
        if labels and fold(label_name) not in labels:
            continue
        artist, title = split_discogs_title(result.get("title") or "")
        artist = clean_name(artist)
        if not artist or artist.lower() == "various" or artist_key(artist) == artist_key(exclude):
            continue
        entry = grouped.setdefault(artist_key(artist), LabelArtist(name=artist))
        want = int(((result.get("community") or {}).get("want")) or 0)
        entry.want += want
        if title and title not in entry.titles:
            entry.titles.append(title)
    artists = sorted(grouped.values(), key=lambda a: -a.want)
    for a in artists:
        owned = index.artist_albums(a.name)
        a.in_library = len(owned)
        a.spotify_id = owned[0].spotify_id if owned else None
        a.titles = a.titles[:3]
    return artists[:16]


async def label_card(src: Sources, index: LibraryIndex, label_id: int, exclude_artist: str = "",
                     with_wiki: bool = True, with_mb: bool = False) -> LabelCard | None:
    data = await src.discogs_get(f"/labels/{label_id}")
    if not data:
        return None
    name = clean_name(data.get("name"))
    links = [u for u in data.get("urls") or [] if isinstance(u, str)]
    parent = data.get("parent_label")
    card = LabelCard(
        id=label_id,
        name=name,
        profile=(profile := clean_profile(data.get("profile"), 3000)),
        profile_fr=await src.french(profile),
        wiki=await src.wikipedia(links) if with_wiki else None,
        parent=Ref(kind="label", id=parent.get("id"), name=clean_name(parent.get("name"))) if parent else None,
        sublabels=[Ref(kind="label", id=s.get("id"), name=clean_name(s.get("name")))
                   for s in data.get("sublabels") or []][:12],
        artists=await label_artists(src, index, name, exclude_artist),
        links=links[:12],
        discogs_url=data.get("uri") or _discogs_url("label", label_id),
        image_url=next((i.get("uri") for i in data.get("images") or [] if i.get("uri")), None),
    )
    if with_mb:
        card.mb, wiki = await musicbrainz.label(src, label_id, name)
        card.wiki = card.wiki or wiki
    return card


async def person_works(src: Sources, index: LibraryIndex, person_id: int, exclude_artist: str,
                       exclude_title: str, limit: int = 6) -> list[Work]:
    """Autres disques d'une personne (producteur, auteur…) pour d'autres artistes, ta bibliothèque d'abord."""
    data = await src.discogs_get(f"/artists/{person_id}/releases", {"sort": "year", "per_page": 100})
    works, seen = [], set()
    for r in (data or {}).get("releases", []):
        artist, title = clean_name(r.get("artist")), (r.get("title") or "").strip()
        if not artist or not title or artist.lower() == "various":
            continue
        if artist_key(artist) == artist_key(exclude_artist) and fold(clean_title(title)) == fold(clean_title(exclude_title)):
            continue
        key = (artist_key(artist), fold(clean_title(title)))
        if key in seen:
            continue
        seen.add(key)
        kind = "master" if r.get("type") == "master" else "release"
        works.append(index.work(artist, title, r.get("year"), r.get("role"), _discogs_url(kind, r.get("id"))))
    others = [w for w in works if artist_key(w.artist) != artist_key(exclude_artist)] or works
    # Ce que tu possèdes, puis les artistes que tu connais, puis le reste, réparti dans le temps.
    others.sort(key=lambda w: (not w.in_library, not w.artist_in_library))
    picked = others[:limit]
    return sorted(picked, key=lambda w: (not w.in_library, not w.artist_in_library, w.year or 9999))


# --------------------------------------------------------------------------- crédits et pistes


def collect_credits(release: dict, index: LibraryIndex) -> tuple[list[CreditGroup], list[Track]]:
    people: dict[str, Person] = {}
    categories: dict[str, set[str]] = defaultdict(set)

    def add(credit: dict, track: str | None = None) -> None:
        name = clean_name(credit.get("name"))
        roles = split_roles(credit.get("role") or "")
        if not name or not roles:
            return
        key = str(credit.get("id") or fold(name))
        person = people.get(key)
        if person is None:
            person = people[key] = Person(id=credit.get("id"), name=name, in_library=len(index.artist_albums(name)))
        for role in roles:
            if role not in person.roles:
                person.roles.append(role)
            categories[key].add(role_category(role)[0])
        tracks = credit.get("tracks") or track
        if tracks and not person.tracks:
            person.tracks = tracks

    for credit in release.get("extraartists") or []:
        add(credit)
    tracks: list[Track] = []
    for t in release.get("tracklist") or []:
        if t.get("type_") not in (None, "track"):
            continue
        writers = []
        for credit in t.get("extraartists") or []:
            add(credit, t.get("position"))
            if any(role_category(r)[0] == "ecriture" for r in split_roles(credit.get("role") or "")):
                writers.append(clean_name(credit.get("name")))
        tracks.append(Track(position=t.get("position") or "", title=t.get("title") or "",
                            duration=t.get("duration") or "", writers=list(dict.fromkeys(writers))))

    groups: dict[str, CreditGroup] = {}
    order = [c[0] for c in CATEGORIES[:5]] + [MUSICIANS[0], "autres"]
    labels = {c[0]: c[1] for c in CATEGORIES} | {MUSICIANS[0]: MUSICIANS[1]}
    for key, person in people.items():
        for cat in categories[key]:
            # Dans chaque catégorie, seulement les rôles qui en relèvent (« Vocals » chez les musiciens…).
            roles = [r for r in person.roles if role_category(r)[0] == cat]
            groups.setdefault(cat, CreditGroup(category=cat, label=labels[cat])).people.append(
                person.model_copy(update={"roles": roles})
            )
    return [groups[c] for c in order if c in groups], tracks


# --------------------------------------------------------------------------- fiche album


def _library_echo(index: LibraryIndex, album: LibraryAlbum) -> list[Work]:
    others = [a for a in index.artist_albums(album.primary_artist) if a.spotify_id != album.spotify_id]
    return [Work(artist=a.primary_artist, title=a.title_clean, year=a.release_year, in_library=True,
                 artist_in_library=True, spotify_id=a.spotify_id) for a in others][:8]


async def build_album_story(src: Sources, index: LibraryIndex, album: LibraryAlbum,
                            match: DiscogsMatch | None) -> AlbumStory:
    # MusicBrainz en parallèle de Discogs (deux services, deux limites de débit distinctes).
    mb_task = asyncio.create_task(musicbrainz.album(src, index, album, match))
    try:
        story = await _discogs_story(src, index, album, match)
        story.mb = await mb_task
    finally:
        mb_task.cancel()  # sans effet s'il est fini ; arrête la recherche si Discogs a échoué
    _add_sessions(story)
    story.reception = await reviews.reception(src, story)  # a besoin des liens Wikipedia trouvés par MusicBrainz
    return story


def _add_sessions(story: AlbumStory) -> None:
    """Studios et dates des sessions selon MusicBrainz, dans les repères et le fil « Le studio »."""
    if not story.mb or not story.mb.sessions:
        return
    if not story.studios:
        story.studios = [s.place for s in story.mb.sessions if s.step == "Enregistrement"][:4]
    sentence = musicbrainz.sessions_sentence(story.mb.sessions)
    if not sentence:
        return
    studio = next((c for c in story.connections if c.kind == "studio"), None)
    if studio:
        studio.sentence = sentence
    else:
        story.connections.append(Connection(kind="studio", title="Le studio", sentence=sentence))


async def _discogs_story(src: Sources, index: LibraryIndex, album: LibraryAlbum,
                         match: DiscogsMatch | None) -> AlbumStory:
    story = AlbumStory(
        spotify_id=album.spotify_id, title=album.title_clean, artist=album.primary_artist,
        cover_url=album.cover_url, spotify_url=album.spotify_url, year=album.release_year,
        genres=album.genres, styles=album.styles, in_library=not FICHE.match(album.spotify_id),
    )
    echo = _library_echo(index, album)
    if echo:
        plural = "s" if len(echo) > 1 else ""
        story.connections.append(Connection(
            kind="library", title="Dans ta bibliothèque",
            sentence=(f"Tu as aussi {len(echo)} autre{plural} album{plural} de {album.primary_artist}."
                      if story.in_library else
                      f"Tu as déjà {len(echo)} album{plural} de {album.primary_artist} dans ta bibliothèque."),
            works=echo,
        ))
    if not match or not match.found or not match.id:
        if album.label:
            story.connections.insert(0, Connection(
                kind="label", title="Label",
                sentence=f"Selon Spotify, cette édition est sortie chez {album.label}. "
                         "L'album n'a pas été trouvé sur Discogs : les crédits ne sont pas disponibles.",
            ))
        return story

    story.found = True
    story.discogs_url = match.url
    story.genres = match.genres or album.genres
    story.styles = match.styles or album.styles
    release_id = match.id
    if match.kind == "master":
        master = await src.discogs_get(f"/masters/{match.id}") or {}
        release_id = master.get("main_release") or None
        story.year = master.get("year") or match.year or story.year
    release = await src.discogs_get(f"/releases/{release_id}") if release_id else None
    release = release or {}
    if match.kind != "master":
        story.year = release.get("year") or match.year or story.year
    story.released = release.get("released_formatted") or release.get("released")
    story.country = release.get("country")
    story.notes = clean_profile(release.get("notes"), 1500)
    story.studios = list(dict.fromkeys(
        clean_name(c.get("name")) for c in release.get("companies") or []
        if c.get("entity_type_name") in ("Recorded At", "Mixed At", "Recorded By")
    ))[:4]

    main_ids = {a.get("id") for a in release.get("artists") or [] if a.get("id") and a.get("id") != VARIOUS_ID}
    main_id = next(iter(a.get("id") for a in release.get("artists") or [] if a.get("id") in main_ids), None)
    story.credits, story.tracks = collect_credits(release, index)

    labels = [l for l in release.get("labels") or [] if l.get("id") and fold(l.get("name") or "") not in NO_LABEL]
    label_info = labels[0] if labels else None
    story.catno = label_info.get("catno") if label_info else None

    artist_task = artist_card(src, index, main_id) if main_id else asyncio.sleep(0, None)
    label_task = (label_card(src, index, label_info["id"], album.primary_artist) if label_info
                  else asyncio.sleep(0, None))
    story.artist_card, story.label, story.notes_fr = await asyncio.gather(  # traductions en parallèle
        artist_task, label_task, src.french(story.notes)
    )

    # Personnes à suivre : production, écriture, arrangements (hors artiste principal), 3 au plus.
    explore: list[Person] = []
    for cat in EXPLORE_CATEGORIES:
        group = next((g for g in story.credits if g.category == cat), None)
        for p in (group.people if group else []):
            if p.id and p.id not in main_ids and p.id != VARIOUS_ID and all(p.id != e.id for e in explore):
                explore.append(p)
    explore = explore[:3]
    person_lists = [await person_works(src, index, p.id, album.primary_artist, album.title_clean) for p in explore]

    connections: list[Connection] = []
    year = f" en {story.year}" if story.year else ""
    if story.label:
        label = story.label
        known = [a for a in label.artists if a.in_library]
        famous = [a.name for a in label.artists if not a.in_library][:4]
        parts = [f"{story.title} est paru{year} chez {label.name}."]
        if label.parent:
            parts.append(f"Ce label dépend de {label.parent.name}.")
        if known:
            parts.append(f"Ce label a aussi publié {join_fr([a.name for a in known[:5]])}, "
                         "que tu as déjà dans ta bibliothèque.")
            if famous:
                parts.append(f"Tu peux y découvrir {join_fr(famous)}.")
        elif famous:
            parts.append(f"Ce label a aussi publié {join_fr(famous)}.")
        works = [Work(artist=a.name, title=a.titles[0] if a.titles else "", in_library=False,
                      artist_in_library=bool(a.in_library), spotify_id=a.spotify_id) for a in label.artists[:8]]
        connections.append(Connection(kind="label", title=f"Le label {label.name}", sentence=" ".join(parts),
                                      ref=Ref(kind="label", id=label.id, name=label.name), works=works))

    card = story.artist_card
    if card and card.members:
        active = [m.name for m in card.members if m.active is not False]
        former = [m.name for m in card.members if m.active is False]
        sentence = f"{card.name} réunit {join_fr(active[:8])}." if active else ""
        if former:
            sentence += f" Anciens membres : {join_fr(former[:8])}."
        solo = [m for m in card.members if m.in_library]
        if solo:
            sentence += f" Tu as aussi des albums de {join_fr([m.name for m in solo])} dans ta bibliothèque."
        connections.append(Connection(kind="members", title="Les membres", sentence=sentence.strip(),
                                      ref=Ref(kind="artist", id=card.id, name=card.name)))
    if card and card.groups:
        connections.append(Connection(
            kind="groups", title="Ses autres groupes",
            sentence=f"{card.name} a aussi joué dans {join_fr([g.name for g in card.groups[:6]])}.",
            ref=Ref(kind="artist", id=card.id, name=card.name),
        ))

    for person, works in zip(explore, person_lists):
        if not works:
            continue
        roles = join_fr([r.lower() for r in person.roles[:2]])
        names = [f"{w.artist} ({w.title}{', ' + str(w.year) if w.year else ''})" for w in works[:3]]
        owned = [w for w in works if w.in_library]
        sentence = f"{person.name} ({roles}) a aussi travaillé sur des disques de {join_fr(names)}."
        if owned:
            sentence += f" Tu as {join_fr([w.title for w in owned[:3]])} dans ta bibliothèque."
        connections.append(Connection(kind="person", title=person.name, sentence=sentence,
                                      ref=Ref(kind="artist", id=person.id, name=person.name), works=works))

    if story.studios:
        connections.append(Connection(kind="studio", title="Le studio",
                                      sentence=f"Enregistré à {join_fr(story.studios)}."))
    story.connections = connections + story.connections

    # À découvrir : disques cités que tu n'as pas, d'artistes que tu ne connais pas encore.
    seen, discoveries = set(), []
    for c in story.connections:
        for w in c.works:
            key = (artist_key(w.artist), fold(w.title))
            if w.in_library or w.artist_in_library or key in seen or not w.title:
                continue
            seen.add(key)
            discoveries.append(w)
    story.discoveries = discoveries[:10]
    return story


async def build_artist_story(src: Sources, index: LibraryIndex, artist_id: int) -> ArtistStory | None:
    card = await artist_card(src, index, artist_id, with_mb=True)
    if card is None:
        return None
    data = await src.discogs_get(f"/artists/{artist_id}/releases", {"sort": "year", "per_page": 100})
    albums, credits, seen = [], [], set()
    for r in (data or {}).get("releases", []):
        artist, title = clean_name(r.get("artist")) or card.name, (r.get("title") or "").strip()
        key = (artist_key(artist), fold(clean_title(title)))
        if not title or key in seen:
            continue
        seen.add(key)
        kind = "master" if r.get("type") == "master" else "release"
        work = index.work(artist, title, r.get("year"), r.get("role"), _discogs_url(kind, r.get("id")))
        if r.get("role") == "Main":
            if kind == "master" or len(albums) < 40:
                albums.append(work)
        elif r.get("role") not in ("UnofficialRelease",):
            credits.append(work)
    library = [Work(artist=a.primary_artist, title=a.title_clean, year=a.release_year, in_library=True,
                    artist_in_library=True, spotify_id=a.spotify_id) for a in index.artist_albums(card.name)]
    credits.sort(key=lambda w: (not w.in_library, not w.artist_in_library))
    return ArtistStory(card=card, albums=albums[:40], credits=credits[:40], library=library)


async def build_label_story(src: Sources, index: LibraryIndex, label_id: int) -> LabelStory | None:
    card = await label_card(src, index, label_id, with_mb=True)
    if card is None:
        return None
    library = []
    for a in card.artists:
        for album in index.artist_albums(a.name)[:3]:
            library.append(Work(artist=album.primary_artist, title=album.title_clean, year=album.release_year,
                                in_library=True, artist_in_library=True, spotify_id=album.spotify_id))
    return LabelStory(card=card, library=library)


# --------------------------------------------------------------------------- albums hors bibliothèque


def _year(value) -> int | None:
    return int(value) if str(value or "").isdigit() and int(value) > 0 else None


async def search_albums(src: Sources, index: LibraryIndex, query: str, limit: int = 24) -> list[SearchHit]:
    """N'importe quel album sur Discogs (fiches « master », sinon éditions), ta bibliothèque signalée."""
    query = query.strip()
    if len(query) < 2:
        return []
    results = ((await src.discogs_get("/database/search", {"q": query, "type": "master", "per_page": limit}))
               or {}).get("results", [])
    kind = "m"
    if not results:
        results = ((await src.discogs_get("/database/search", {"q": query, "type": "release", "per_page": limit}))
                   or {}).get("results", [])
        kind = "r"
    hits, seen = [], set()
    for r in results:
        artist, title = split_discogs_title(r.get("title") or "")
        artist = clean_name(artist)
        if not r.get("id") or not title or (artist_key(artist), fold(clean_title(title))) in seen:
            continue
        seen.add((artist_key(artist), fold(clean_title(title))))
        owned = index.find(artist, title)
        cover = r.get("cover_image") or r.get("thumb")
        hits.append(SearchHit(
            fiche=f"{kind}{r['id']}", artist=artist, title=title, year=_year(r.get("year")),
            cover_url=None if not cover or cover.endswith("spacer.gif") else cover,
            styles=(r.get("style") or r.get("genre") or [])[:3],
            in_library=owned is not None, spotify_id=owned.spotify_id if owned else None,
        ))
    return hits


async def discogs_album(src: Sources, index: LibraryIndex, fiche: str) -> tuple[LibraryAlbum, DiscogsMatch] | None:
    """Album décrit par sa fiche Discogs ("m123" ou "r123"), qu'il soit dans ta bibliothèque ou non."""
    m = FICHE.match(fiche)
    if not m:
        return None
    kind, id_ = ("master" if m.group(1) == "m" else "release"), int(m.group(2))
    data = await src.discogs_get(f"/{kind}s/{id_}")
    if not data:
        return None
    artist = clean_name(next((a.get("name") for a in data.get("artists") or [] if a.get("name")), "")) or "Divers"
    title = (data.get("title") or "").strip()
    match = DiscogsMatch(
        found=True, kind=kind, id=id_, title=title, year=_year(data.get("year")),
        genres=data.get("genres") or [], styles=data.get("styles") or [],
        url=data.get("uri") or _discogs_url(kind, id_),
    )
    owned = index.find(artist, title)
    if owned is not None:
        return owned, match
    cover = next((i.get("uri") for i in data.get("images") or [] if i.get("uri")), None)
    album = LibraryAlbum(
        spotify_id=fiche, title=title, title_clean=clean_title(title) or title, artists=[artist],
        primary_artist=artist, artist_ids=[], album_type="album", release_year=match.year,
        cover_url=cover, genres=match.genres, styles=match.styles,
        match_key=match_key(artist, title), search_query=f"{artist} {title}",
    )
    return album, match

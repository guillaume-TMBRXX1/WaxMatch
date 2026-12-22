import time

from pydantic import BaseModel, Field


class Ref(BaseModel):
    """Renvoi vers une fiche Discogs (artiste ou label), cliquable dans l'onglet Culture."""

    kind: str  # "artist" | "label"
    id: int | None = None
    name: str
    active: bool | None = None  # membres d'un groupe : encore actif ?
    in_library: int = 0  # nombre d'albums de cet artiste dans ta bibliothèque


class Work(BaseModel):
    """Un disque cité (autre sortie d'un label, d'un producteur…), comparé à ta bibliothèque."""

    artist: str
    title: str
    year: int | None = None
    role: str | None = None  # rôle de la personne sur ce disque (Producer, Written-By…)
    discogs_url: str | None = None
    artist_id: int | None = None
    in_library: bool = False  # cet album précis est dans ta bibliothèque
    artist_in_library: bool = False  # tu as au moins un album de cet artiste
    spotify_id: str | None = None  # album de ta bibliothèque correspondant
    fiche: str | None = None  # fiche Culture du disque sur Discogs : "m123" (master) ou "r123" (édition)


class Wiki(BaseModel):
    title: str
    extract: str
    url: str
    lang: str


class MbLink(BaseModel):
    label: str  # « Site officiel », « Bandcamp »…
    url: str


class MbMember(BaseModel):
    """Membre d'un groupe (ou groupe d'un musicien) selon MusicBrainz, avec sa période et ses instruments."""

    name: str
    mbid: str
    period: str | None = None  # « 1965 – 1970 », « depuis 1991 »
    instruments: list[str] = []
    active: bool = True
    original: bool = False  # membre fondateur
    discogs_id: int | None = None  # pour ouvrir sa fiche Culture
    in_library: int = 0


class MbArtist(BaseModel):
    mbid: str
    url: str
    kind: str | None = None  # Personne, Groupe, Orchestre…
    disambiguation: str | None = None
    disambiguation_fr: str | None = None
    facts: list[str] = []  # « Né le 26 mai 1926 à Alton (États-Unis) », « Groupe britannique »…
    genres: list[str] = []
    members: list[MbMember] = []
    member_of: list[MbMember] = []
    links: list[MbLink] = []
    annotation: str = ""
    annotation_fr: str | None = None


class MbLabel(BaseModel):
    mbid: str
    url: str
    facts: list[str] = []  # « Fondé en 1939 », « Code LC 00383 »…
    founders: list[str] = []
    genres: list[str] = []
    links: list[MbLink] = []
    annotation: str = ""
    annotation_fr: str | None = None


class ArtistCard(BaseModel):
    id: int
    name: str
    real_name: str | None = None
    profile: str = ""
    profile_fr: str | None = None  # traduction française de la biographie Discogs
    wiki: Wiki | None = None
    members: list[Ref] = []
    groups: list[Ref] = []
    aliases: list[Ref] = []
    links: list[str] = []
    discogs_url: str | None = None
    image_url: str | None = None
    mb: MbArtist | None = None  # MusicBrainz (fiche artiste seulement)


class LabelArtist(BaseModel):
    name: str
    titles: list[str] = []
    want: int = 0  # popularité sur Discogs (somme des « wants » de ses disques chez ce label)
    in_library: int = 0
    spotify_id: str | None = None  # un de ses albums dans ta bibliothèque


class LabelCard(BaseModel):
    id: int
    name: str
    profile: str = ""
    profile_fr: str | None = None  # traduction française de l'histoire du label
    wiki: Wiki | None = None
    parent: Ref | None = None
    sublabels: list[Ref] = []
    artists: list[LabelArtist] = []
    links: list[str] = []
    discogs_url: str | None = None
    image_url: str | None = None
    mb: MbLabel | None = None  # MusicBrainz (fiche label seulement)


class Person(BaseModel):
    """Une personne créditée sur l'album, avec tous ses rôles."""

    id: int | None = None
    name: str
    roles: list[str] = []
    tracks: str | None = None
    in_library: int = 0


class CreditGroup(BaseModel):
    category: str
    label: str
    people: list[Person] = []


class Track(BaseModel):
    position: str = ""
    title: str
    duration: str = ""
    writers: list[str] = []


class Connection(BaseModel):
    """Un « fil à tirer » : une phrase et les disques qu'elle cite."""

    kind: str  # label | person | members | groups | studio | library
    title: str
    sentence: str
    ref: Ref | None = None  # fiche à ouvrir pour aller plus loin
    works: list[Work] = []


class MbSession(BaseModel):
    """Lieu où l'album a été enregistré, mixé ou masterisé, avec les dates."""

    step: str  # Enregistrement, Mixage, Mastering…
    place: str
    area: str | None = None
    dates: str | None = None


class MbPlayer(BaseModel):
    """Musicien et ce qu'il joue (instruments traduits), sur tout l'album ou certaines pistes."""

    name: str
    instruments: list[str] = []
    tracks: list[str] = []  # positions ; vide = tout l'album
    in_library: int = 0


class MbTrack(BaseModel):
    position: str
    title: str
    length: str = ""
    writers: list[str] = []  # compositeurs, paroliers
    cover: bool = False  # reprise d'un morceau existant
    samples: list[str] = []  # « Artiste — Titre » des morceaux échantillonnés
    sampled_by: list[str] = []  # morceaux d'artistes de ta bibliothèque qui échantillonnent celui-ci


class MbAlbum(BaseModel):
    mbid: str
    url: str
    first_release: str | None = None  # « 17 août 1959 »
    kind: str | None = None  # Album, Album live, Bande originale…
    genres: list[str] = []
    rating: float | None = None  # sur 5
    votes: int = 0
    lists: list[str] = []  # séries : « 1001 Albums You Must Hear Before You Die (n° 28) »
    recorded: str | None = None  # période d'enregistrement, toutes sessions confondues
    sessions: list[MbSession] = []
    players: list[MbPlayer] = []
    tracks: list[MbTrack] = []
    links: list[MbLink] = []
    wiki: Wiki | None = None  # article Wikipedia de l'album (via Wikidata)
    wikipedia: list[str] = []  # toutes les pages Wikipedia de l'album (français, anglais…)
    annotation: str = ""
    annotation_fr: str | None = None


class Rating(BaseModel):
    publication: str  # « AllMusic », « Pitchfork »
    score: str  # « 4,5/5 », « 9,6/10 », « A+ »
    value: float | None = None  # note ramenée entre 0 et 1 (étoiles côté site)
    url: str | None = None  # la critique elle-même


class Review(BaseModel):
    publication: str
    author: str | None = None
    date: str | None = None  # année ou date de parution
    score: str | None = None
    excerpt: str  # la phrase de Wikipedia, avec la citation du critique
    excerpt_fr: str | None = None
    url: str | None = None


class Reception(BaseModel):
    """Accueil critique d'un album, d'après Wikipedia (texte sous licence CC BY-SA, sources citées)."""
    ratings: list[Rating] = []
    aggregate: str | None = None  # « Metacritic : 74/100 »
    highlights: list[Review] = []  # une ou deux critiques mises en avant
    summary: str = ""  # synthèse de l'accueil (quelques paragraphes)
    summary_fr: str | None = None
    lang: str = "en"  # langue de la synthèse
    sources: list[MbLink] = []  # articles Wikipedia utilisés (licence CC BY-SA : à citer)


class StoryText(BaseModel):
    text: str
    model: str
    created_at: float = Field(default_factory=time.time)


class SearchHit(BaseModel):
    """Résultat de recherche Discogs : n'importe quel album, dans ta bibliothèque ou non."""

    fiche: str  # "m123" ou "r123"
    artist: str
    title: str
    year: int | None = None
    cover_url: str | None = None
    styles: list[str] = []
    in_library: bool = False
    spotify_id: str | None = None


class AlbumStory(BaseModel):
    spotify_id: str  # identifiant Spotify, ou fiche Discogs ("m123") pour un album hors bibliothèque
    in_library: bool = True
    title: str
    artist: str
    cover_url: str | None = None
    spotify_url: str | None = None
    year: int | None = None
    released: str | None = None
    country: str | None = None
    genres: list[str] = []
    styles: list[str] = []
    found: bool = False  # trouvé sur Discogs
    discogs_url: str | None = None
    notes: str = ""
    notes_fr: str | None = None  # traduction française des notes de pochette
    catno: str | None = None
    label: LabelCard | None = None
    studios: list[str] = []
    artist_card: ArtistCard | None = None
    credits: list[CreditGroup] = []
    tracks: list[Track] = []
    connections: list[Connection] = []
    discoveries: list[Work] = []
    mb: MbAlbum | None = None  # MusicBrainz
    reception: Reception | None = None  # accueil critique (Wikipedia)
    text: StoryText | None = None
    built_at: float = Field(default_factory=time.time)


class ArtistStory(BaseModel):
    card: ArtistCard
    albums: list[Work] = []  # ses propres disques (rôle principal)
    credits: list[Work] = []  # disques d'autres artistes auxquels il a participé
    library: list[Work] = []  # ses albums présents dans ta bibliothèque


class LabelStory(BaseModel):
    card: LabelCard
    library: list[Work] = []


class SpotifyCandidate(BaseModel):
    """Album Spotify proposé pour l'ajout à ta bibliothèque."""

    spotify_id: str
    title: str
    artist: str
    year: int | None = None
    album_type: str | None = None
    total_tracks: int | None = None
    cover_url: str | None = None
    url: str | None = None
    score: float = 0  # ressemblance avec l'album de la fiche (0 à 100)
    in_library: bool = False

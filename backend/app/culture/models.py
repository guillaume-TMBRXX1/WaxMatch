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

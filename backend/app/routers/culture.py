from fastapi import APIRouter, Depends, HTTPException, Request

from app.culture.models import AlbumStory, ArtistStory, LabelStory, SearchHit, SpotifyCandidate, StoryText
from app.culture.service import (
    FICHE,
    LibraryIndex,
    build_album_story,
    build_artist_story,
    build_label_story,
    discogs_album,
    search_albums,
)
from app.culture.sources import Sources
from app.culture.writer import WriterError, write_story
from app.deps import get_discogs, get_spotify
from app.discogs.client import DiscogsClient, DiscogsError
from app.discogs.service import find_match
from app.routers.library import load_library
from app.spotify.client import SpotifyAPIError, SpotifyClient
from app.spotify.normalize import artist_key, clean_title, fold, similarity

router = APIRouter(prefix="/culture", tags=["culture"])


def _sources(request: Request, discogs: DiscogsClient) -> Sources:
    state = request.app.state
    settings = state.settings
    return Sources(discogs, state.http, state.culture_cache, settings.geocoder_user_agent,
                   settings.culture_cache_days, state.translator,
                   mb_limiter=state.musicbrainz_limiter if settings.musicbrainz_enabled else None,
                   mb_user_agent=settings.musicbrainz_user_agent)


async def _album(request: Request, spotify: SpotifyClient, spotify_id: str, discogs: DiscogsClient):
    """Album de ta bibliothèque (identifiant Spotify), ou n'importe quel album par sa fiche Discogs ("m123")."""
    albums = await load_library(request, spotify, refresh=False)
    index = LibraryIndex(albums)
    if FICHE.match(spotify_id):
        try:
            found = await discogs_album(_sources(request, discogs), index, spotify_id)
        except DiscogsError as exc:
            raise HTTPException(status_code=502, detail=f"Discogs indisponible : {exc}") from exc
        if found is None:
            raise HTTPException(status_code=404, detail="Album introuvable sur Discogs")
        return found[0], index, found[1]
    album = next((a for a in albums if spotify_id in (a.spotify_id, *a.duplicates)), None)
    if album is None:
        raise HTTPException(status_code=404, detail="Album absent de ta bibliothèque Spotify")
    return album, index, None


async def _text(request: Request, match_key: str) -> StoryText | None:
    cached = await request.app.state.culture_cache.get(f"text:{match_key}", None)
    return StoryText.model_validate(cached) if isinstance(cached, dict) else None


@router.get("/status")
async def culture_status(request: Request):
    settings = request.app.state.settings
    return {"writer": request.app.state.anthropic is not None, "model": settings.anthropic_model,
            "translator": request.app.state.translator.engine,
            "discogs": bool(settings.discogs_token), "musicbrainz": settings.musicbrainz_enabled}


@router.get("/albums/{spotify_id}", response_model=AlbumStory)
async def album_story(
    spotify_id: str,
    request: Request,
    refresh: bool = False,
    spotify: SpotifyClient = Depends(get_spotify),
    discogs: DiscogsClient = Depends(get_discogs),
):
    """Histoire d'un album : label, artiste, membres, crédits, et les liens avec ta bibliothèque (gratuit)."""
    album, index, match = await _album(request, spotify, spotify_id, discogs)
    store = request.app.state.discogs_store
    src = _sources(request, discogs)
    if refresh:
        src.ttl = 0
    try:
        match = match or store.get(album.match_key)
        if match is None:
            match = await find_match(discogs, album, request.app.state.settings.discogs_match_threshold)
            store.put(album.match_key, match)
            await store.save()
        story = await build_album_story(src, index, album, match)
    except DiscogsError as exc:
        raise HTTPException(status_code=502, detail=f"Discogs indisponible : {exc}") from exc
    story.text = await _text(request, album.match_key)
    return story


@router.post("/albums/{spotify_id}/text", response_model=StoryText)
async def album_text(
    spotify_id: str,
    request: Request,
    refresh: bool = False,
    spotify: SpotifyClient = Depends(get_spotify),
    discogs: DiscogsClient = Depends(get_discogs),
):
    """Chronique rédigée par Claude à partir des faits de la fiche (payant, gardée ensuite)."""
    client = request.app.state.anthropic
    if client is None:
        raise HTTPException(status_code=503, detail="Rédaction non configurée : ajoute le secret ANTHROPIC_API_KEY")
    album, index, match = await _album(request, spotify, spotify_id, discogs)
    if not refresh and (cached := await _text(request, album.match_key)):
        return cached
    store = request.app.state.discogs_store
    try:
        story = await build_album_story(_sources(request, discogs), index, album, match or store.get(album.match_key))
    except DiscogsError as exc:
        raise HTTPException(status_code=502, detail=f"Discogs indisponible : {exc}") from exc
    try:
        text = await write_story(client, request.app.state.settings.anthropic_model, story)
    except WriterError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    await request.app.state.culture_cache.put(f"text:{album.match_key}", text.model_dump())
    return text


@router.get("/albums/{spotify_id}/spotify", response_model=list[SpotifyCandidate])
async def spotify_candidates(
    spotify_id: str,
    request: Request,
    spotify: SpotifyClient = Depends(get_spotify),
    discogs: DiscogsClient = Depends(get_discogs),
):
    """Versions Spotify de l'album d'une fiche, la plus ressemblante d'abord (pour l'ajouter à ta bibliothèque)."""
    album, index, _ = await _album(request, spotify, spotify_id, discogs)
    owned = {a.spotify_id for a in index.by_album.values()} | {d for a in index.by_album.values() for d in a.duplicates}
    try:
        items = await spotify.search_albums(f"album:{album.title_clean} artist:{album.primary_artist}")
        if not items:
            items = await spotify.search_albums(f"{album.primary_artist} {album.title_clean}")
    except SpotifyAPIError as exc:
        raise HTTPException(status_code=502, detail=f"Recherche Spotify impossible ({exc.status})") from exc
    candidates = []
    for item in items:
        artist = ", ".join(a.get("name", "") for a in item.get("artists") or [])
        title = item.get("name") or ""
        score = min(similarity(fold(clean_title(title)), fold(album.title_clean)),
                    max((similarity(artist_key(a.get("name", "")), artist_key(album.primary_artist))
                         for a in item.get("artists") or []), default=0))
        year = (item.get("release_date") or "")[:4]
        candidates.append(SpotifyCandidate(
            spotify_id=item["id"], title=title, artist=artist, year=int(year) if year.isdigit() else None,
            album_type=item.get("album_type"), total_tracks=item.get("total_tracks"),
            cover_url=next((i.get("url") for i in item.get("images") or [] if i.get("url")), None),
            url=(item.get("external_urls") or {}).get("spotify"), score=round(score, 1),
            in_library=item["id"] in owned,
        ))
    candidates.sort(key=lambda c: (-c.score, c.album_type != "album"))
    return [c for c in candidates if c.score >= 60][:5]


@router.post("/spotify/{album_id}/save")
async def save_to_library(album_id: str, request: Request, spotify: SpotifyClient = Depends(get_spotify)):
    """Ajoute un album Spotify à ta bibliothèque, puis recharge celle-ci ; renvoie l'identifiant de sa fiche."""
    if "user-library-modify" not in spotify.tokens.scope.split():
        raise HTTPException(status_code=403, detail="reconnexion : autorise l'ajout d'albums en te reconnectant à Spotify")
    try:
        await spotify.save_album(album_id)
    except SpotifyAPIError as exc:
        if exc.status == 403:
            raise HTTPException(status_code=403, detail="Spotify refuse l'ajout : reconnecte-toi à Spotify, "
                                                        "puis réessaie") from exc
        raise HTTPException(status_code=502, detail=f"Ajout impossible ({exc.status})") from exc
    albums = await load_library(request, spotify, refresh=True)
    album = next((a for a in albums if album_id in (a.spotify_id, *a.duplicates)), None)
    return {"saved": True, "spotify_id": album.spotify_id if album else album_id, "total": len(albums)}


@router.get("/search", response_model=list[SearchHit])
async def search(
    request: Request,
    q: str,
    spotify: SpotifyClient = Depends(get_spotify),
    discogs: DiscogsClient = Depends(get_discogs),
):
    """Cherche n'importe quel album sur Discogs (gratuit) ; ceux de ta bibliothèque sont signalés."""
    index = LibraryIndex(await load_library(request, spotify, refresh=False))
    try:
        return await search_albums(_sources(request, discogs), index, q)
    except DiscogsError as exc:
        raise HTTPException(status_code=502, detail=f"Discogs indisponible : {exc}") from exc


@router.get("/artists/{artist_id}", response_model=ArtistStory)
async def artist_story(
    artist_id: int,
    request: Request,
    spotify: SpotifyClient = Depends(get_spotify),
    discogs: DiscogsClient = Depends(get_discogs),
):
    """Fiche d'un artiste ou d'une personne créditée : bio, groupes, disques, crédits."""
    index = LibraryIndex(await load_library(request, spotify, refresh=False))
    try:
        story = await build_artist_story(_sources(request, discogs), index, artist_id)
    except DiscogsError as exc:
        raise HTTPException(status_code=502, detail=f"Discogs indisponible : {exc}") from exc
    if story is None:
        raise HTTPException(status_code=404, detail="Artiste introuvable sur Discogs")
    return story


@router.get("/labels/{label_id}", response_model=LabelStory)
async def label_story(
    label_id: int,
    request: Request,
    spotify: SpotifyClient = Depends(get_spotify),
    discogs: DiscogsClient = Depends(get_discogs),
):
    """Fiche d'un label : histoire, label parent, artistes phares, ce que tu en as déjà."""
    index = LibraryIndex(await load_library(request, spotify, refresh=False))
    try:
        story = await build_label_story(_sources(request, discogs), index, label_id)
    except DiscogsError as exc:
        raise HTTPException(status_code=502, detail=f"Discogs indisponible : {exc}") from exc
    if story is None:
        raise HTTPException(status_code=404, detail="Label introuvable sur Discogs")
    return story

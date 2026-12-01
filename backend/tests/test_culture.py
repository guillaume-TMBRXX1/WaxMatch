"""Onglet Culture : fiche album (label, membres, crédits, liens avec la bibliothèque) et chronique rédigée."""

import json

import httpx
import httpx2
from fastapi.testclient import TestClient

from app.config import Settings
from app.culture.markup import clean_name, clean_profile, join_fr
from app.culture.service import role_category
from app.culture.sources import wikipedia_page
from app.discogs.models import DiscogsMatch
from app.main import create_app
from tests.test_api import fake_spotify
from tests.test_offers import _login


def test_markup_and_helpers():
    assert clean_name("Booker T. Jones (2)") == "Booker T. Jones"
    assert clean_name("Steve Cropper*") == "Steve Cropper"
    text = "Founded by [a=Jim Stewart] and [a12345]. See [url=https://x]the site[/url]. [b]Memphis[/b] soul on [l=Stax]."
    assert clean_profile(text) == "Founded by Jim Stewart and. See the site. Memphis soul on Stax."
    assert clean_profile("mot " * 50, limit=20).endswith("…")
    assert join_fr(["A", "B", "C"]) == "A, B et C" and join_fr(["A"]) == "A" and join_fr([]) == ""
    assert role_category("Producer")[0] == "production"
    assert role_category("Executive-Producer")[0] == "autres"
    assert role_category("Written-By")[0] == "ecriture"
    assert role_category("Arranged By [Horns]")[0] == "arrangement"
    assert role_category("Bass, Vocals")[0] == "musiciens"
    assert role_category("Mastered By")[0] == "son"
    links = ["https://www.daftpunk.com", "https://en.wikipedia.org/wiki/Daft_Punk", "https://fr.wikipedia.org/wiki/Daft_Punk"]
    assert wikipedia_page(links) == ("fr", "Daft Punk")
    assert wikipedia_page(links[:2]) == ("en", "Daft Punk")
    assert wikipedia_page(links[:1]) is None


RELEASE_11 = {
    "id": 11, "year": 2001, "country": "Europe", "released_formatted": "12 Mar 2001",
    "notes": "Recorded at [a=Daft Punk]'s studio.",
    "artists": [{"id": 1, "name": "Daft Punk"}],
    "labels": [{"id": 5, "name": "Virgin", "catno": "V2940"}],
    "companies": [{"name": "Daft House", "entity_type_name": "Recorded At"},
                  {"name": "Sterling Sound", "entity_type_name": "Mastered At"}],
    "extraartists": [
        {"id": 8, "name": "Thomas Bangalter", "role": "Producer"},
        {"id": 7, "name": "Todd Edwards", "role": "Written-By, Vocals", "tracks": "A3"},
        {"id": 1, "name": "Daft Punk", "role": "Producer"},
        {"id": 20, "name": "Cédric Hervet", "role": "Design"},
    ],
    "tracklist": [
        {"position": "A1", "title": "One More Time", "duration": "5:20", "type_": "track",
         "extraartists": [{"id": 30, "name": "Romanthony", "role": "Written-By"}]},
        {"position": "", "title": "Face A", "type_": "heading"},
        {"position": "A3", "title": "Face To Face", "duration": "4:00", "type_": "track"},
    ],
}


SAVED: list = []


def fake_culture(calls: list):
    def handler(request: httpx.Request) -> httpx.Response:
        host, path, params = request.url.host, request.url.path, request.url.params
        calls.append((host, path))
        if host == "api.discogs.com":
            if path == "/masters/100":
                return httpx.Response(200, json={"id": 100, "main_release": 11, "year": 2001, "title": "Discovery",
                                                 "artists": [{"id": 1, "name": "Daft Punk"}]})
            if path == "/masters/200":
                return httpx.Response(200, json={
                    "id": 200, "main_release": 11, "year": 1998, "title": "Music Sounds Better With You",
                    "artists": [{"id": 8, "name": "Stardust (4)"}], "styles": ["French House"],
                    "images": [{"uri": "https://i.discogs.com/stardust.jpg"}],
                    "uri": "https://www.discogs.com/master/200"})
            if path == "/releases/11":
                return httpx.Response(200, json=RELEASE_11)
            if path == "/artists/1":
                return httpx.Response(200, json={
                    "id": 1, "name": "Daft Punk", "profile": "French duo formed by [a=Thomas Bangalter].",
                    "urls": ["https://en.wikipedia.org/wiki/Daft_Punk"],
                    "members": [{"id": 8, "name": "Thomas Bangalter", "active": True},
                                {"id": 9, "name": "Guy-Manuel de Homem-Christo", "active": True}],
                })
            if path == "/labels/5":
                return httpx.Response(200, json={
                    "id": 5, "name": "Virgin", "profile": "British label.",
                    "parent_label": {"id": 50, "name": "EMI"}, "sublabels": [{"id": 51, "name": "Hut"}],
                })
            if path == "/database/search":
                if params.get("q") == "stardust":
                    if params["type"] == "master":
                        return httpx.Response(200, json={"results": []})  # pas de master : repli sur les éditions
                    return httpx.Response(200, json={"results": [
                        {"id": 300, "title": "Stardust (4) - Music Sounds Better With You", "year": "1998",
                         "cover_image": "https://i.discogs.com/s.jpg", "style": ["French House"]},
                    ]})
                if params.get("q") == "discovery":
                    return httpx.Response(200, json={"results": [
                        {"id": 100, "title": "Daft Punk - Discovery", "year": "2001",
                         "cover_image": "https://st.discogs.com/images/spacer.gif"},
                        {"id": 200, "title": "Stardust (4) - Music Sounds Better With You", "year": "1998"},
                        {"id": 201, "title": "Stardust - Music Sounds Better With You", "year": "1998"},
                    ]})
                if "label" not in params:  # recherche de correspondances lancée par la bibliothèque
                    return httpx.Response(200, json={"results": []})
                assert params["label"] == "Virgin" and params["type"] == "master"
                return httpx.Response(200, json={"results": [
                    {"title": "Massive Attack - Mezzanine", "label": ["Virgin"], "community": {"want": 900}},
                    {"title": "Miles Davis - Kind Of Blue", "label": ["Virgin", "Columbia"], "community": {"want": 500}},
                    {"title": "Daft Punk - Homework", "label": ["Virgin"], "community": {"want": 2000}},
                    {"title": "Autre - Disque", "label": ["Virgin Megastore"], "community": {"want": 9999}},
                ]})
            if path == "/artists/8/releases":
                return httpx.Response(200, json={"releases": [
                    {"id": 100, "type": "master", "artist": "Daft Punk", "title": "Discovery", "year": 2001, "role": "Main"},
                    {"id": 200, "type": "master", "artist": "Stardust", "title": "Music Sounds Better With You",
                     "year": 1998, "role": "Producer"},
                    {"id": 201, "type": "release", "artist": "Miles Davis", "title": "Kind of Blue", "year": 1959,
                     "role": "Remix"},
                ]})
            if path == "/artists/7/releases":
                return httpx.Response(200, json={"releases": []})
            return httpx.Response(404)
        if host == "en.wikipedia.org":
            assert request.headers["User-Agent"].startswith("WaxMatch")
            return httpx.Response(200, json={"query": {"pages": {"1": {"langlinks": [{"lang": "fr", "*": "Daft Punk"}]}}}})
        if host == "fr.wikipedia.org":
            assert path == "/api/rest_v1/page/summary/Daft_Punk"
            return httpx.Response(200, json={"type": "standard", "title": "Daft Punk", "extract": "Duo de musique électronique.",
                                             "content_urls": {"desktop": {"page": "https://fr.wikipedia.org/wiki/Daft_Punk"}}})
        if host == "api-free.deepl.com":
            assert request.headers["Authorization"] == "DeepL-Auth-Key DK:fx"
            body = json.loads(request.content)
            calls.append(("deepl", body))
            assert body["target_lang"] == "FR"
            return httpx.Response(200, json={"translations": [
                {"detected_source_language": "EN", "text": "FR: " + body["text"][0]}]})
        if host == "api.spotify.com" and path == "/v1/search":
            assert params["type"] == "album" and int(params["limit"]) <= 10
            return httpx.Response(200, json={"albums": {"items": [
                {"id": "sp9", "name": "Music Sounds Better With You (Remixes)", "album_type": "single",
                 "artists": [{"name": "Stardust"}], "release_date": "1998-07-01", "images": []},
                {"id": "sp1", "name": "Music Sounds Better With You", "album_type": "album", "total_tracks": 4,
                 "artists": [{"name": "Stardust"}], "release_date": "1998",
                 "images": [{"url": "https://i.scdn.co/x.jpg"}], "external_urls": {"spotify": "https://open/sp1"}},
                {"id": "sp5", "name": "Autre chose", "album_type": "album", "artists": [{"name": "Quelqu'un"}],
                 "release_date": "2010"},
            ]}})
        if host == "api.spotify.com" and path == "/v1/me/library":
            assert request.method == "PUT" and params["uris"] == "spotify:album:sp1"
            SAVED.append("sp1")
            return httpx.Response(200)
        if host == "api.spotify.com" and path == "/v1/me/albums" and SAVED:
            data = fake_spotify(request).json()
            data["items"].append({"added_at": "2026-12-01T00:00:00Z", "album": {
                "id": "sp1", "name": "Music Sounds Better With You", "album_type": "album", "release_date": "1998",
                "artists": [{"id": "ar9", "name": "Stardust"}], "images": []}})
            return httpx.Response(200, json=data)
        return fake_spotify(request)

    return handler


def fake_claude(calls: list):
    def handler(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.read())
        kind = "translate" if body["system"].startswith("Tu traduis") else "anthropic"
        calls.append((kind, body))
        assert "AK" in (request.headers.get("x-api-key", ""), request.headers.get("authorization", "").removeprefix("Bearer "))
        assert "server-side-fallback-2026-07-01" in request.headers["anthropic-beta"]
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": body["model"],
            "content": [{"type": "text", "text": "Traduit : " + body["messages"][0]["content"] if kind == "translate"
                         else "## L'album\nDiscovery est paru en 2001 chez Virgin."}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 300},
        })

    return httpx2.MockTransport(handler)


def _culture_app(calls, **extra):
    settings = Settings(
        spotify_client_id="cid", spotify_client_secret="secret",
        spotify_redirect_uri="https://testserver/auth/callback", frontend_url="https://testserver/done",
        session_secret="s", cookie_secure=False, discogs_token="DT", discogs_min_interval=0, **extra,
    )
    return create_app(settings, transport=httpx.MockTransport(fake_culture(calls)), anthropic_transport=fake_claude(calls))


def test_album_story_links_label_people_and_library():
    calls: list = []
    with TestClient(_culture_app(calls), base_url="https://testserver") as client:
        _login(client, namur=False)
        client.app.state.discogs_store.put("daft punk|discovery", DiscogsMatch(
            found=True, kind="master", id=100, url="https://www.discogs.com/master/100", genres=["Electronic"]))
        assert client.get("/culture/status").json()["writer"] is False

        story = client.get("/culture/albums/al1").json()
        assert story["found"] and story["year"] == 2001 and story["catno"] == "V2940"
        assert story["studios"] == ["Daft House"]
        assert story["notes"] == "Recorded at Daft Punk's studio."
        assert story["artist_card"]["wiki"]["extract"] == "Duo de musique électronique."
        assert story["artist_card"]["profile"] == "French duo formed by Thomas Bangalter."

        label = story["label"]
        assert label["parent"]["name"] == "EMI"
        # Les disques de Daft Punk et d'un autre label au nom proche sont écartés ; tri par popularité.
        assert [a["name"] for a in label["artists"]] == ["Massive Attack", "Miles Davis"]
        assert label["artists"][1]["in_library"] == 1 and label["artists"][1]["spotify_id"] == "al2"

        credits = {g["category"]: g for g in story["credits"]}
        assert [p["name"] for p in credits["production"]["people"]] == ["Thomas Bangalter", "Daft Punk"]
        assert {p["name"] for p in credits["ecriture"]["people"]} == {"Todd Edwards", "Romanthony"}
        assert credits["musiciens"]["people"][0] == {"id": 7, "name": "Todd Edwards", "roles": ["Vocals"],
                                                     "tracks": "A3", "in_library": 0}
        assert story["tracks"][0]["writers"] == ["Romanthony"] and len(story["tracks"]) == 2

        by_kind = {c["kind"]: c for c in story["connections"]}
        assert by_kind["label"]["sentence"] == (
            "Discovery est paru en 2001 chez Virgin. Ce label dépend de EMI. Ce label a aussi publié Miles Davis, "
            "que tu as déjà dans ta bibliothèque. Tu peux y découvrir Massive Attack."
        )
        assert by_kind["members"]["sentence"] == "Daft Punk réunit Thomas Bangalter et Guy-Manuel de Homem-Christo."
        person = by_kind["person"]
        assert person["ref"] == {"kind": "artist", "id": 8, "name": "Thomas Bangalter", "active": None, "in_library": 0}
        # Ce que tu possèdes d'abord (Kind of Blue), l'album lui-même exclu.
        assert [w["title"] for w in person["works"]] == ["Kind of Blue", "Music Sounds Better With You"]
        assert person["works"][0]["in_library"] and person["works"][0]["spotify_id"] == "al2"
        assert "Tu as Kind of Blue dans ta bibliothèque." in person["sentence"]
        assert by_kind["studio"]["sentence"] == "Enregistré à Daft House."
        assert [d["artist"] for d in story["discoveries"]] == ["Massive Attack", "Stardust"]
        assert story["text"] is None

        # Deuxième ouverture : tout vient du cache, aucune requête externe.
        before = len(calls)
        client.get("/culture/albums/al1")
        assert len(calls) == before

        assert client.post("/culture/albums/al1/text").status_code == 503  # pas de clé Anthropic

        artist = client.get("/culture/artists/8").status_code
        assert artist == 404  # fiche absente du faux Discogs
        label_story = client.get("/culture/labels/5").json()
        assert [w["title"] for w in label_story["library"]] == ["Discovery", "Kind of Blue"]


def test_album_not_on_discogs_and_written_text():
    calls: list = []
    with TestClient(_culture_app(calls, anthropic_api_key="AK"), base_url="https://testserver") as client:
        _login(client, namur=False)
        client.app.state.discogs_store.put("miles davis|kind of blue", DiscogsMatch(found=False))
        story = client.get("/culture/albums/al2").json()
        assert story["found"] is False and story["connections"] == []
        assert client.get("/culture/albums/inconnu").status_code == 404

        client.app.state.discogs_store.put("daft punk|discovery", DiscogsMatch(found=True, kind="master", id=100))
        text = client.post("/culture/albums/al1/text").json()
        assert text["text"].startswith("## L'album") and text["model"] == "claude-opus-5-5"
        sent = next(c[1] for c in calls if c[0] == "anthropic")
        assert sent["model"] == "claude-opus-5-5" and sent["fallbacks"] == "default"
        assert sent["output_config"] == {"effort": "low"}
        facts = json.loads(sent["messages"][0]["content"].split("\n", 1)[1].rsplit("\n\n", 1)[0])
        assert facts["label"]["nom"] == "Virgin"
        assert facts["label"]["artistes_phares"][1] == {"nom": "Miles Davis", "disques": ["Kind Of Blue"],
                                                       "dans_ta_bibliotheque": True}

        # Gardé : ni nouvelle requête à Claude, et joint à la fiche.
        client.post("/culture/albums/al1/text")
        assert sum(1 for c in calls if c[0] == "anthropic") == 1
        assert client.get("/culture/albums/al1").json()["text"]["text"] == text["text"]


def test_discogs_texts_translated_once_with_deepl_or_claude():
    calls: list = []
    with TestClient(_culture_app(calls, deepl_api_key="DK:fx", anthropic_api_key="AK"),
                    base_url="https://testserver") as client:
        _login(client, namur=False)
        client.app.state.discogs_store.put("daft punk|discovery", DiscogsMatch(found=True, kind="master", id=100))
        assert client.get("/culture/status").json()["translator"] == "deepl"  # DeepL prioritaire (gratuit)
        story = client.get("/culture/albums/al1").json()
        assert story["artist_card"]["profile"] == "French duo formed by Thomas Bangalter."
        assert story["artist_card"]["profile_fr"] == "FR: French duo formed by Thomas Bangalter."
        assert story["label"]["profile_fr"] == "FR: British label."
        assert story["notes_fr"] == "FR: Recorded at Daft Punk's studio."
        assert sum(1 for c in calls if c[0] == "deepl") == 3
        # Fiche label ouverte ensuite, puis album rouvert : traductions reprises du cache.
        assert client.get("/culture/labels/5").json()["card"]["profile_fr"] == "FR: British label."
        client.get("/culture/albums/al1")
        assert sum(1 for c in calls if c[0] == "deepl") == 3

    calls = []
    with TestClient(_culture_app(calls, anthropic_api_key="AK"), base_url="https://testserver") as client:
        _login(client, namur=False)
        client.app.state.discogs_store.put("daft punk|discovery", DiscogsMatch(found=True, kind="master", id=100))
        assert client.get("/culture/status").json()["translator"] == "claude"
        story = client.get("/culture/albums/al1").json()
        assert story["label"]["profile_fr"] == "Traduit : British label."
        sent = [c[1] for c in calls if c[0] == "translate"]
        assert len(sent) == 3 and all(b["model"] == "claude-opus-5-5" for b in sent)

    calls = []
    with TestClient(_culture_app(calls), base_url="https://testserver") as client:  # aucun moteur
        _login(client, namur=False)
        client.app.state.discogs_store.put("daft punk|discovery", DiscogsMatch(found=True, kind="master", id=100))
        assert client.get("/culture/status").json()["translator"] is None
        assert client.get("/culture/albums/al1").json()["label"]["profile_fr"] is None


def test_search_any_album_and_open_its_story():
    calls: list = []
    with TestClient(_culture_app(calls), base_url="https://testserver") as client:
        _login(client, namur=False)
        assert client.get("/culture/search", params={"q": "a"}).json() == []
        hits = client.get("/culture/search", params={"q": "discovery"}).json()
        # Doublons d'un même album fusionnés, ta bibliothèque signalée, image vide ignorée.
        assert [(h["fiche"], h["in_library"], h["spotify_id"]) for h in hits] == [("m100", True, "al1"), ("m200", False, None)]
        assert hits[0]["cover_url"] is None and hits[1]["artist"] == "Stardust"
        fallback = client.get("/culture/search", params={"q": "stardust"}).json()
        assert [h["fiche"] for h in fallback] == ["r300"] and fallback[0]["styles"] == ["French House"]

        story = client.get("/culture/albums/m200").json()
        assert story["spotify_id"] == "m200" and story["in_library"] is False
        assert story["title"] == "Music Sounds Better With You" and story["artist"] == "Stardust"
        assert story["year"] == 1998 and story["cover_url"] == "https://i.discogs.com/stardust.jpg"
        assert story["found"] and story["label"]["name"] == "Virgin"  # édition principale lue comme d'habitude
        # Les disques cités ouvrent à leur tour leur fiche Culture.
        person = next(c for c in story["connections"] if c["kind"] == "person")
        assert "r201" in {w["fiche"] for w in person["works"]}

        owned = client.get("/culture/albums/m100").json()
        assert owned["spotify_id"] == "al1" and owned["in_library"] is True
        assert client.get("/culture/albums/m999").status_code == 404


def test_add_album_to_spotify_library_from_culture():
    SAVED.clear()
    calls: list = []
    with TestClient(_culture_app(calls), base_url="https://testserver") as client:
        _login(client, namur=False)
        candidates = client.get("/culture/albums/m200/spotify").json()
        # La version la plus ressemblante d'abord ; l'album sans rapport est écarté.
        assert [c["spotify_id"] for c in candidates] == ["sp1", "sp9"]
        assert candidates[0]["score"] == 100 and candidates[0]["year"] == 1998 and not candidates[0]["in_library"]

        # Jeton obtenu avant l'ajout du droit d'écriture : il faut se reconnecter.
        r = client.post("/culture/spotify/sp1/save")
        assert r.status_code == 403 and r.json()["detail"].startswith("reconnexion")
        assert not SAVED

        for tokens in client.app.state.store._data.values():  # comme après une reconnexion
            tokens.scope = "user-library-read user-library-modify"
        r = client.post("/culture/spotify/sp1/save").json()
        assert r == {"saved": True, "spotify_id": "sp1", "total": 3} and SAVED == ["sp1"]
        # L'album fait désormais partie de la bibliothèque : sa fiche Discogs renvoie vers lui.
        assert client.get("/culture/albums/m200").json()["in_library"] is True
    SAVED.clear()

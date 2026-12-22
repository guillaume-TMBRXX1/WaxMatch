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
        if host.endswith("wikipedia.org") and params.get("action") == "parse":
            calls.append(("wikitext", host, params["page"]))
            if params["page"] == "Discovery (Daft Punk album)":
                return httpx.Response(200, json={"parse": {"title": params["page"], "wikitext": DISCOVERY_WIKITEXT}})
            return httpx.Response(200, json={"parse": {"title": params["page"], "wikitext": "''Discovery'' est un album."}})
        if host == "en.wikipedia.org":
            assert request.headers["User-Agent"].startswith("WaxMatch")
            return httpx.Response(200, json={"query": {"pages": {"1": {"langlinks": [{"lang": "fr", "*": "Daft Punk"}]}}}})
        if host == "musicbrainz.org":
            return fake_musicbrainz(request)
        if host == "www.wikidata.org":
            assert params["ids"] == "Q1" and params["sitefilter"] == "frwiki|enwiki"
            return httpx.Response(200, json={"entities": {"Q1": {"sitelinks": {
                "frwiki": {"title": "Discovery (album)"}, "enwiki": {"title": "Discovery (Daft Punk album)"}}}}})
        if host == "fr.wikipedia.org" and path.endswith("/Discovery_(album)"):
            return httpx.Response(200, json={"type": "standard", "title": "Discovery (album)",
                                             "extract": "Deuxième album studio de Daft Punk.",
                                             "content_urls": {"desktop": {"page": "https://fr.wikipedia.org/wiki/Discovery_(album)"}}})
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


MB_DOWN: list = []  # chemins MusicBrainz qui répondent 503 (service surchargé)


DISCOVERY_WIKITEXT = """{{Infobox album
| name = Discovery
| artist = [[Daft Punk]]
}}
''Discovery'' is the second album.

==Critical reception==
{{Music ratings
| MC = 74/100<ref name="MC"/>
| rev1 = [[AllMusic]]
| rev1Score = {{Rating|5|5}}<ref name="Bush"/>
| rev2 = ''[[Pitchfork (website)|Pitchfork]]''
| rev2Score = 6.4/10<ref name="Schreiber">{{cite web|last=Schreiber|first=Ryan|url=https://pitchfork.com/reviews/discovery|website=Pitchfork|date=2001}}</ref>
| rev3 = ''[[Rolling Stone]]''
| rev3Score = {{Rating|3|5}}<ref name="Ratliff"/>
| rev4 = ''[[Q (magazine)|Q]]''
| rev4Score = B+
}}
At [[Metacritic]], ''Discovery'' has an average score of 74.<ref name="MC">{{cite web|url=http://www.metacritic.com/x|website=[[Metacritic]]}}</ref> [[AllMusic]]'s John Bush said Daft Punk had developed a sound "worthy of bygone [[electro-pop]] technicians".<ref name="Bush">{{cite web|last=Bush|first=John|url=https://www.allmusic.com/album/discovery|website=[[AllMusic]]|date=12 March 2001}}</ref>

Ben Ratliff from ''[[Rolling Stone]]'' found most songs "muddled – not only in the spectrum between serious and jokey".<ref name="Ratliff">{{cite magazine|last=Ratliff|first=Ben|date=5 March 2001|url=https://www.rollingstone.com/discovery|magazine=[[Rolling Stone]]}}</ref> Others were puzzled.

==Track listing==
# One More Time
"""


def fake_musicbrainz(request: httpx.Request) -> httpx.Response:
    path, params = request.url.path, request.url.params
    assert "github.com/guillaume-TMBRXX1/WaxMatch" in request.headers["User-Agent"]
    assert params["fmt"] == "json"
    if any(path.startswith(p) for p in MB_DOWN):
        return httpx.Response(503, headers={"Retry-After": "0"})
    if path == "/ws/2/url":
        resource = params["resource"]
        if resource == "https://www.discogs.com/master/100":
            assert params["inc"] == "release-group-rels"
            return httpx.Response(200, json={"relations": [
                {"type": "discogs", "target-type": "release_group", "release_group": {"id": "rg1", "title": "Discovery"}}]})
        if resource == "https://www.discogs.com/artist/1":
            return httpx.Response(200, json={"relations": [
                {"type": "discogs", "target-type": "artist", "artist": {"id": "mb-dp", "name": "Daft Punk"}}]})
        return httpx.Response(404, json={"error": "Not Found"})
    if path == "/ws/2/release-group/rg1":
        return httpx.Response(200, json={
            "id": "rg1", "title": "Discovery", "first-release-date": "2001-03-12", "primary-type": "Album",
            "secondary-types": [], "rating": {"value": 4.3, "votes-count": 12},
            "genres": [{"name": "disco", "count": 2}, {"name": "french house", "count": 5}],
            "annotation": "'''Discovery''' is the second album. See [https://example.org|the site].",
            "relations": [
                {"type": "part of", "target-type": "series", "attribute-values": {"number": "912"},
                 "series": {"name": "1001 Albums You Must Hear Before You Die"}},
                {"type": "wikidata", "target-type": "url", "url": {"resource": "https://www.wikidata.org/wiki/Q1"}},
                {"type": "allmusic", "target-type": "url", "url": {"resource": "https://www.allmusic.com/album/x"}},
                {"type": "discogs", "target-type": "url", "url": {"resource": "https://www.discogs.com/master/100"}},
            ]})
    if path == "/ws/2/release":
        assert params["release-group"] == "rg1" and params["status"] == "official"
        return httpx.Response(200, json={"releases": [{"id": "r2", "date": "2001-03-26"}, {"id": "r1", "date": "2001-03-12"},
                                                      {"id": "r3"}]})
    if path == "/ws/2/release/r1":
        assert "recording-level-rels" in params["inc"] and "work-level-rels" in params["inc"]
        recorded = {"type": "recorded at", "target-type": "place", "begin": "1997-09", "end": "2000-07",
                    "place": {"id": "p1", "name": "Daft House", "area": {"name": "Paris"}}}
        return httpx.Response(200, json={"id": "r1", "release-group": {"id": "rg1"}, "relations": [
            {"type": "mastered at", "target-type": "place", "place": {"id": "p2", "name": "Translab", "area": {"name": "Paris"}}},
            {"type": "instrument", "target-type": "artist", "artist": {"id": "a8", "name": "Thomas Bangalter"},
             "attributes": ["synthesizer", "keyboard"]},
        ], "media": [{"position": 1, "tracks": [
            {"number": "1", "title": "One More Time", "length": 320357, "recording": {"id": "rec1", "relations": [
                recorded,
                {"type": "vocal", "target-type": "artist", "artist": {"id": "a30", "name": "Romanthony"},
                 "attributes": ["lead vocals"]},
                {"type": "performance", "target-type": "work", "attributes": [], "work": {"id": "w1", "relations": [
                    {"type": "composer", "target-type": "artist", "artist": {"name": "Romanthony"}},
                    {"type": "writer", "target-type": "artist", "artist": {"name": "Thomas Bangalter"}}]}},
            ]}},
            {"number": "2", "title": "Digital Love", "length": 301000, "recording": {"id": "rec2", "relations": [
                recorded,
                {"type": "samples material", "direction": "forward", "target-type": "recording",
                 "recording": {"title": "I Love You More", "artist-credit": [{"name": "George Duke"}]}},
                # Samplé ensuite : par un artiste de ta bibliothèque (gardé), par un inconnu (écarté).
                {"type": "samples material", "direction": "backward", "target-type": "recording",
                 "recording": {"title": "So What (Remix)", "artist-credit": [{"name": "Miles Davis"}]}},
                {"type": "samples material", "direction": "backward", "target-type": "recording",
                 "recording": {"title": "Mashup", "artist-credit": [{"name": "Inconnu"}]}},
                {"type": "DJ-mix", "target-type": "recording", "begin": "2007-06-14", "end": "2007-06-14",
                 "recording": {"title": "Mix"}},
                {"type": "instrument", "target-type": "artist", "artist": {"id": "a99", "name": "DJ Falcon"},
                 "attributes": ["talk box"]},
                {"type": "performance", "target-type": "work", "attributes": ["cover"], "work": {"relations": []}},
            ]}},
        ]}]})
    if path == "/ws/2/release-group":  # recherche titre + artiste
        assert params["query"] == 'releasegroup:"Kind of Blue" AND artist:"Miles Davis"'
        return httpx.Response(200, json={"release-groups": []})
    if path == "/ws/2/artist/mb-dp":
        return httpx.Response(200, json={
            "id": "mb-dp", "name": "Daft Punk", "type": "Group", "country": "FR",
            "area": {"name": "France", "type": "Country"}, "begin-area": {"name": "Paris"},
            "life-span": {"begin": "1993", "end": "2021-02-22", "ended": True},
            "disambiguation": "French electronic duo", "genres": [{"name": "french house", "count": 9}],
            "relations": [
                {"type": "member of band", "direction": "backward", "target-type": "artist", "begin": "1993",
                 "end": "2021-02-22", "ended": True, "attributes": ["original", "synthesizer"],
                 "artist": {"id": "mb-tb", "name": "Thomas Bangalter"}},
                {"type": "member of band", "direction": "backward", "target-type": "artist", "begin": "1993",
                 "end": "2021", "ended": True, "attributes": ["original"],
                 "artist": {"id": "mb-gm", "name": "Guy-Manuel de Homem-Christo"}},
                {"type": "official homepage", "target-type": "url", "url": {"resource": "https://www.daftpunk.com"}},
                {"type": "social network", "target-type": "url", "url": {"resource": "https://www.instagram.com/daftpunk"}},
            ]})
    if path == "/ws/2/label":  # recherche par nom (lien Discogs absent)
        assert params["query"] == 'label:"Virgin"'
        return httpx.Response(200, json={"labels": [{"id": "mb-v", "name": "Virgin", "score": 100},
                                                    {"id": "mb-va", "name": "Virgin Records America", "score": 80}]})
    if path == "/ws/2/label/mb-v":
        return httpx.Response(200, json={
            "id": "mb-v", "name": "Virgin", "type": "Original Production", "country": "GB",
            "area": {"name": "United Kingdom", "type": "Country"}, "life-span": {"begin": "1972"},
            "label-code": 3098, "relations": [
                {"type": "label founder", "direction": "backward", "target-type": "artist",
                 "artist": {"name": "Richard Branson"}}]})
    return httpx.Response(404, json={"error": "Not Found"})


def _culture_app(calls, **extra):
    extra = {"musicbrainz_enabled": False, "musicbrainz_min_interval": 0} | extra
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


def test_musicbrainz_enriches_album_artist_and_label():
    calls: list = []
    MB_DOWN.clear()
    with TestClient(_culture_app(calls, musicbrainz_enabled=True, deepl_api_key="DK:fx"),
                    base_url="https://testserver") as client:
        _login(client, namur=False)
        client.app.state.discogs_store.put("daft punk|discovery", DiscogsMatch(
            found=True, kind="master", id=100, url="https://www.discogs.com/master/100"))
        assert client.get("/culture/status").json()["musicbrainz"] is True

        story = client.get("/culture/albums/al1").json()
        mb = story["mb"]
        assert mb["mbid"] == "rg1" and mb["url"] == "https://musicbrainz.org/release-group/rg1"
        assert mb["first_release"] == "12 mars 2001" and mb["kind"] == "Album"
        assert mb["genres"] == ["french house", "disco"] and mb["rating"] == 4.3 and mb["votes"] == 12
        assert mb["lists"] == ["1001 Albums You Must Hear Before You Die (n° 912)"]
        assert mb["recorded"] == "septembre 1997 – juillet 2000"
        assert mb["sessions"] == [
            {"step": "Enregistrement", "place": "Daft House", "area": "Paris", "dates": "septembre 1997 – juillet 2000"},
            {"step": "Mastering", "place": "Translab", "area": "Paris", "dates": None},
        ]
        # Instruments traduits : dictionnaire, puis DeepL pour le reste (un seul envoi).
        assert mb["players"] == [
            {"name": "Thomas Bangalter", "instruments": ["synthétiseur", "claviers"], "tracks": [], "in_library": 0},
            {"name": "Romanthony", "instruments": ["chant principal"], "tracks": ["1"], "in_library": 0},
            {"name": "DJ Falcon", "instruments": ["FR: talk box"], "tracks": ["2"], "in_library": 0},
        ]
        assert mb["tracks"][0] == {"position": "1", "title": "One More Time", "length": "5:20",
                                   "writers": ["Romanthony", "Thomas Bangalter"], "cover": False, "samples": [],
                                   "sampled_by": []}
        assert mb["tracks"][1]["cover"] and mb["tracks"][1]["samples"] == ["George Duke — I Love You More"]
        assert mb["tracks"][1]["sampled_by"] == ["Miles Davis — So What (Remix)"]
        assert mb["links"] == [{"label": "AllMusic", "url": "https://www.allmusic.com/album/x"}]  # Discogs déjà affiché
        assert mb["wiki"]["extract"] == "Deuxième album studio de Daft Punk." and mb["wiki"]["lang"] == "fr"
        assert mb["annotation"] == "Discovery is the second album. See the site."
        assert mb["annotation_fr"] == "FR: Discovery is the second album. See the site."
        # Accueil critique d'après Wikipedia : notes, deux critiques (consensus puis autre voix), synthèse.
        rec = story["reception"]
        assert rec["aggregate"] == "Metacritic : 74/100"
        assert [(r["publication"], r["score"], r["value"]) for r in rec["ratings"]] == [
            ("AllMusic", "5/5", 1.0), ("Pitchfork", "6,4/10", 0.64), ("Rolling Stone", "3/5", 0.6), ("Q", "B+", 0.85)]
        assert rec["ratings"][0]["url"] == "https://www.allmusic.com/album/discovery"
        first, second = rec["highlights"]
        assert (first["publication"], first["author"], first["date"], first["score"]) == ("AllMusic", "John Bush", "2001", "5/5")
        assert first["url"] == "https://www.allmusic.com/album/discovery"
        assert first["excerpt"] == ("AllMusic's John Bush said Daft Punk had developed a sound "
                                    "\"worthy of bygone electro-pop technicians\".")
        assert first["excerpt_fr"] == "FR: " + first["excerpt"]
        assert (second["publication"], second["author"]) == ("Rolling Stone", "Ben Ratliff")
        assert rec["summary"].startswith("At Metacritic, Discovery has an average score of 74.")
        assert "John Bush" not in rec["summary"]  # déjà mise en avant
        assert rec["summary_fr"] == "FR: " + rec["summary"] and rec["lang"] == "en"
        assert rec["sources"] == [{"label": "Wikipedia (en) : Discovery (Daft Punk album)",
                                   "url": "https://en.wikipedia.org/wiki/Discovery_%28Daft_Punk_album%29"}]

        # Le fil « Le studio » profite des dates des sessions.
        studio = next(c for c in story["connections"] if c["kind"] == "studio")
        assert studio["sentence"] == ("Enregistré à Daft House (Paris), septembre 1997 – juillet 2000. "
                                      "Masterisé à Translab (Paris).")

        # Rouverte : rien ne repart (cache).
        before = len(calls)
        client.get("/culture/albums/al1")
        assert len(calls) == before

        artist = client.get("/culture/artists/1").json()["card"]
        amb = artist["mb"]
        assert amb["kind"] == "Groupe" and amb["disambiguation_fr"] == "FR: French electronic duo"
        assert amb["facts"] == ["Origine : France", "Formé en 1993 à Paris", "Séparé le 22 février 2021"]
        assert [(m["name"], m["period"], m["instruments"], m["original"], m["discogs_id"]) for m in amb["members"]] == [
            ("Guy-Manuel de Homem-Christo", "1993 – 2021", [], True, 9),
            ("Thomas Bangalter", "1993 – 2021", ["synthétiseur"], True, 8),
        ]
        assert [link["label"] for link in amb["links"]] == ["Site officiel", "Instagram"]

        label = client.get("/culture/labels/5").json()["card"]["mb"]
        assert label["facts"] == ["Maison de disques", "Origine : Royaume-Uni", "Fondé en 1972", "Code LC 03098"]
        assert label["founders"] == ["Richard Branson"]

        # Introuvable, ou MusicBrainz surchargé : la fiche reste complète sans lui.
        client.app.state.discogs_store.put("miles davis|kind of blue", DiscogsMatch(found=False))
        assert client.get("/culture/albums/al2").json()["mb"] is None
        MB_DOWN.append("/ws/2/release-group")
        client.app.state.culture_cache.memory.clear()
        down = client.get("/culture/albums/al2")
        assert down.status_code == 200 and down.json()["mb"] is None
    MB_DOWN.clear()


def test_musicbrainz_helpers():
    from app.culture.musicbrainz import clean_annotation, fr_date, period, when

    assert fr_date("1959-03-01") == "1er mars 1959" and fr_date("1959-08") == "août 1959" and fr_date("1959") == "1959"
    assert when("1959-03-02") == "le 2 mars 1959" and when("1959") == "en 1959"
    assert period("1965", "1970") == "1965 – 1970" and period("1991", None) == "depuis 1991"
    assert period("1991", None, ended=True) == "1991 – …" and period(None, "1970") == "jusqu'en 1970"
    assert clean_annotation("== Story ==\n* one\n[https://a.b]") == "## Story\n• one\nhttps://a.b"


def test_musicbrainz_links_origin_and_names():
    from app.culture.musicbrainz import _origin, links_from, mb_name

    rels = [{"target-type": "url", "type": t, "url": {"resource": u}} for t, u in [
        ("official site", "https://www.bluenote.com/"),
        ("streaming", "https://music.yandex.com/artist/1"),  # « x.com » ne doit pas lui donner le nom de X
        ("social network", "https://x.com/daftpunk"),
        ("other databases", "https://rateyourmusic.com/artist/x"),
        ("discography entry", "https://www.theaudiodb.com/a"),
        ("wikidata", "https://www.wikidata.org/wiki/Q42"),
        ("review", "https://pitchfork.com/reviews/x"),
        ("streaming", "https://www.deezer.com/artist/1"),
        ("streaming", "https://www.deezer.com/artist/2"),
    ]]
    links, wiki, qid = links_from(rels)
    assert [link.label for link in links] == ["Site officiel", "X (Twitter)", "Critique (Pitchfork)", "Deezer"]
    assert qid == "Q42" and wiki == []
    assert _origin({"country": "US", "area": {"name": "United States", "iso-3166-1-codes": ["US"]}}) == "États-Unis"
    assert _origin({"country": "US", "area": {"name": "Alton"}}) == "Alton (États-Unis)"
    assert _origin({"area": {"name": "New York"}}) == "New York"
    assert mb_name("Guy\u2010Manuel de Homem\u2010Christo") == "Guy-Manuel de Homem-Christo"


def test_reviews_helpers():
    from app.culture import reviews as rv

    assert rv.score_text("{{Rating|4.5|5}}<ref name=x/>") == ("4,5/5", 0.9)
    assert rv.score_text("{{Rating-10|8}}") == ("8/10", 0.8)
    assert rv.score_text("9.6/10") == ("9,6/10", 0.96)
    assert rv.score_text("A–") == ("A−", 0.9)
    assert rv.plain("[[Pitchfork (website)|Pitchfork]]'s ''Discovery''{{'}}s {{lang|fr|fête}}<ref>x</ref>") \
        == "Pitchfork's Discovery’s fête"
    # Citation en encadré annoncée par « a écrit : » et référence AllMusic écrite à la main.
    text = ("{{Album ratings|rev1=[[AllMusic]]|rev1Score={{rating|5|5}}<ref name=\"E\">Erlewine, Stephen Thomas. "
            "[{{AllMusic|class=album|id=r1|pure_url=yes}} Review]. [[AllMusic]].</ref>}}\n"
            "==Reception and legacy==\nIn a review, [[AllMusic]] editor Stephen Thomas Erlewine stated:\n\n"
            "{{Quote|It towers above its peers, a universally acknowledged standard.<ref name=\"E\"/>}}\n")
    rated, _ = rv.ratings(text)
    assert rated[0].url == "https://www.allmusic.com/album/r1"
    reviews, _ = rv.highlights(rv.reception_section(text, "en"), rv.ref_definitions(text), rated)
    assert reviews[0].author == "Stephen Thomas Erlewine"
    assert reviews[0].excerpt.endswith('stated: "It towers above its peers, a universally acknowledged standard."')

"""Sources de l'onglet Culture : Discogs (fiches, crédits), MusicBrainz (sessions, instruments, repères)
et Wikipedia (résumés), mises en cache.

Tout est gratuit. Les réponses sont gardées 30 jours (mémoire + base) : une fiche déjà ouverte
se recharge instantanément, et les artistes ou labels partagés entre albums ne sont demandés qu'une fois.
"""

import asyncio
import logging
import re
import time
from typing import Any
from urllib.parse import quote, unquote, urlparse

import httpx

from app.culture.models import Wiki
from app.discogs.client import DiscogsClient

log = logging.getLogger("waxmatch.culture")
DAY = 86400
_MISSING = object()
MB_BASE = "https://musicbrainz.org/ws/2"


class CultureCache:
    """Clé -> valeur JSON, en mémoire et (si un pool est fourni) dans la table culture_cache."""

    def __init__(self, pool=None):
        self.pool = pool
        self.memory: dict[str, tuple[float, Any]] = {}

    async def get(self, key: str, max_age: float | None) -> Any:
        """Valeur en cache, ou `_MISSING` si absente ou trop ancienne (`max_age=None` : sans limite)."""
        hit = self.memory.get(key)
        if hit is None and self.pool is not None:
            row = await self.pool.fetchrow(
                "select data, extract(epoch from fetched_at) as ts from culture_cache where key = $1", key
            )
            if row is not None:
                hit = (float(row["ts"]), row["data"]["v"])
                self.memory[key] = hit
        if hit is None or (max_age is not None and time.time() - hit[0] > max_age):
            return _MISSING
        return hit[1]

    async def put(self, key: str, value: Any) -> None:
        now = time.time()
        self.memory[key] = (now, value)
        if self.pool is not None:
            await self.pool.execute(
                """
                insert into culture_cache (key, data, fetched_at) values ($1, $2, to_timestamp($3))
                on conflict (key) do update set data = excluded.data, fetched_at = excluded.fetched_at
                """,
                key, {"v": value}, now,
            )


class Sources:
    def __init__(self, discogs: DiscogsClient, http: httpx.AsyncClient, cache: CultureCache, user_agent: str,
                 ttl_days: float = 30, translator=None, mb_limiter=None, mb_user_agent: str | None = None):
        self.translator = translator  # app.culture.translate.Translator, facultatif
        self.mb_limiter = mb_limiter  # RateLimiter partagé ; None = MusicBrainz désactivé
        self.mb_user_agent = mb_user_agent or user_agent
        self.discogs = discogs
        self.http = http
        self.cache = cache
        self.user_agent = user_agent
        self.ttl = ttl_days * DAY
        self.requests = 0  # requêtes réellement envoyées (hors cache)

    async def discogs_get(self, path: str, params: dict | None = None) -> Any:
        key = "discogs:" + path + ("?" + "&".join(f"{k}={v}" for k, v in sorted(params.items())) if params else "")
        cached = await self.cache.get(key, self.ttl)
        if cached is not _MISSING:
            return cached
        self.requests += 1
        data = await self.discogs.get(path, params=params)  # None si 404 (gardé aussi, pour ne pas redemander)
        await self.cache.put(key, data)
        return data

    @property
    def musicbrainz(self) -> bool:
        return self.mb_limiter is not None

    async def mb_get(self, path: str, params: dict | None = None) -> Any:
        """Réponse JSON de l'API MusicBrainz (None si absente ou injoignable ; les 404 sont gardés en cache)."""
        if self.mb_limiter is None:
            return None
        params = {**(params or {}), "fmt": "json"}
        key = "mb:" + path + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        cached = await self.cache.get(key, self.ttl)
        if cached is not _MISSING:
            return cached
        for attempt in range(3):
            await self.mb_limiter.wait()  # 1 requête par seconde au plus (règle de MusicBrainz)
            self.requests += 1
            try:
                resp = await self.http.get(MB_BASE + path, params=params,
                                           headers={"User-Agent": self.mb_user_agent, "Accept": "application/json"})
            except httpx.HTTPError as exc:
                log.info("MusicBrainz indisponible (%s)", exc)
                return None
            if resp.status_code in (429, 503) and attempt < 2:
                # Service surchargé (fréquent depuis une adresse partagée) : on patiente puis on réessaie.
                wait = resp.headers.get("Retry-After", "")
                self.mb_limiter.penalize(min(float(wait), 10) if wait.isdigit() else 2 * (attempt + 1))
                continue
            if resp.status_code == 404:
                await self.cache.put(key, None)
                return None
            if resp.status_code != 200:
                log.info("MusicBrainz %s sur %s", resp.status_code, path)
                return None
            try:
                data = resp.json()
            except ValueError:
                return None
            await self.cache.put(key, data)
            return data
        return None

    async def wikidata_links(self, qid: str) -> list[str]:
        """Liens Wikipedia (français puis anglais) d'une entité Wikidata."""
        data = await self._wiki_json("https://www.wikidata.org/w/api.php", {
            "action": "wbgetentities", "ids": qid, "props": "sitelinks", "sitefilter": "frwiki|enwiki",
            "format": "json",
        })
        sitelinks = (((data or {}).get("entities") or {}).get(qid) or {}).get("sitelinks") or {}
        links = []
        for site, lang in (("frwiki", "fr"), ("enwiki", "en")):
            title = (sitelinks.get(site) or {}).get("title")
            if title:
                links.append(f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}")
        return links

    async def french(self, text: str) -> str | None:
        """Traduction française d'un texte Discogs (None sans moteur de traduction)."""
        if self.translator is None:
            return None
        return await self.translator.to_french(text, self.cache)

    async def _wiki_json(self, url: str, params: dict | None = None) -> Any:
        key = "wiki:" + url + ("?" + "&".join(f"{k}={v}" for k, v in sorted(params.items())) if params else "")
        cached = await self.cache.get(key, self.ttl)
        if cached is not _MISSING:
            return cached
        for attempt in range(2):
            self.requests += 1
            try:
                resp = await self.http.get(url, params=params, headers={"User-Agent": self.user_agent})
                if resp.status_code in (429, 503) and attempt == 0:
                    # Trop de requêtes (adresse partagée) : Wikimedia demande de patienter.
                    wait = resp.headers.get("Retry-After", "")
                    await asyncio.sleep(min(float(wait), 5) if wait.isdigit() else 2)
                    continue
                if resp.status_code not in (200, 404):
                    log.info("Wikipedia indisponible (%s)", resp.status_code)
                    return None  # pas mis en cache : on réessaiera
                data = resp.json() if resp.status_code == 200 else None
            except (httpx.HTTPError, ValueError) as exc:
                log.info("Wikipedia indisponible (%s)", exc)
                return None
            await self.cache.put(key, data)
            return data
        return None

    async def wikipedia(self, links: list[str], lang: str = "fr") -> Wiki | None:
        """Résumé Wikipedia à partir des liens d'une fiche Discogs (en français si l'article existe)."""
        page = wikipedia_page(links, prefer=lang)
        if page is None:
            return None
        src_lang, title = page
        if src_lang != lang:
            data = await self._wiki_json(
                f"https://{src_lang}.wikipedia.org/w/api.php",
                {"action": "query", "prop": "langlinks", "lllang": lang, "titles": title,
                 "format": "json", "redirects": 1},
            )
            pages = ((data or {}).get("query") or {}).get("pages") or {}
            translated = next((p["langlinks"][0].get("*") for p in pages.values() if p.get("langlinks")), None)
            if translated:
                src_lang, title = lang, translated
        summary = await self._wiki_json(
            f"https://{src_lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'), safe='')}"
        )
        if not summary or summary.get("type") == "disambiguation" or not summary.get("extract"):
            return None
        url = ((summary.get("content_urls") or {}).get("desktop") or {}).get("page")
        return Wiki(
            title=summary.get("title") or title,
            extract=summary["extract"],
            url=url or f"https://{src_lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
            lang=src_lang,
        )


_WIKI = re.compile(r"^(?:https?:)?//([a-z\-]+)\.(?:m\.)?wikipedia\.org/wiki/(.+)$", re.IGNORECASE)


def wikipedia_page(links: list[str], prefer: str = "fr") -> tuple[str, str] | None:
    """(langue, titre) du meilleur lien Wikipedia : français d'abord, puis anglais, puis autre."""
    found: list[tuple[str, str]] = []
    for link in links or []:
        m = _WIKI.match((link or "").strip())
        if m:
            title = unquote(urlparse(link).path.split("/wiki/", 1)[1]).replace("_", " ").split("#")[0]
            found.append((m.group(1).lower(), title))
    if not found:
        return None
    order = {prefer: 0, "en": 1}
    return min(found, key=lambda f: order.get(f[0], 2))

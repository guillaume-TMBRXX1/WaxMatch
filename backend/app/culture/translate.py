"""Traduction en français des textes Discogs (biographies, histoires de labels), gardée pour toujours.

Deux moteurs, au choix :
- DeepL (secret DEEPL_API_KEY) : l'offre « API Free » traduit 500 000 caractères par mois gratuitement ;
- sinon Claude (secret ANTHROPIC_API_KEY), quelques centimes par texte.
Chaque texte n'est traduit qu'une fois (cache par empreinte du texte), puis partagé entre toutes les fiches.
Sans moteur, ou en cas d'erreur, le texte original reste affiché.
"""

import hashlib
import logging

import anthropic
import httpx

from app.culture.sources import _MISSING

log = logging.getLogger("waxmatch.culture")

SYSTEM = """Tu traduis en français des textes tirés de Discogs : biographies d'artistes, histoires de labels, notes de pochette.
- Traduction fidèle et naturelle, sans rien ajouter, retirer ni commenter.
- Garde tels quels les noms propres, titres de disques et de morceaux, noms de labels et de studios, références de catalogue et mentions légales (℗, ©).
- Garde les retours à la ligne et les paragraphes.
- Si le texte est déjà en français, renvoie-le tel quel.
Réponds uniquement par la traduction."""


class Translator:
    def __init__(self, http: httpx.AsyncClient, deepl_key: str | None = None,
                 claude: anthropic.AsyncAnthropic | None = None, claude_model: str | None = None):
        self.http = http
        self.deepl_key = (deepl_key or "").strip() or None
        self.claude = claude
        self.claude_model = claude_model

    @property
    def engine(self) -> str | None:
        if self.deepl_key:
            return "deepl"
        if self.claude is not None:
            return "claude"
        return None

    async def _deepl(self, text: str) -> str:
        host = "api-free.deepl.com" if self.deepl_key.endswith(":fx") else "api.deepl.com"
        resp = await self.http.post(
            f"https://{host}/v2/translate",
            headers={"Authorization": f"DeepL-Auth-Key {self.deepl_key}"},
            json={"text": [text], "target_lang": "FR", "preserve_formatting": True},
            timeout=30,
        )
        if resp.status_code == 456:
            raise RuntimeError("quota DeepL du mois atteint")
        resp.raise_for_status()
        return resp.json()["translations"][0]["text"]

    async def _claude(self, text: str) -> str:
        response = await self.claude.beta.messages.create(
            model=self.claude_model,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": text}],
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("traduction refusée")
        return "\n".join(b.text for b in response.content if b.type == "text").strip()

    async def to_french(self, text: str, cache) -> str | None:
        """Traduction française (en cache si déjà faite), ou None si indisponible."""
        if not text or self.engine is None:
            return None
        key = f"tr:fr:{hashlib.sha256(text.encode()).hexdigest()}"
        cached = await cache.get(key, None)
        if cached is not _MISSING:
            return cached
        try:
            translated = await (self._deepl(text) if self.engine == "deepl" else self._claude(text))
        except (httpx.HTTPError, anthropic.APIError, RuntimeError, KeyError, ValueError) as exc:
            log.warning("Traduction impossible (%s) : %s", self.engine, exc)
            return None  # pas mis en cache : on réessaiera à la prochaine ouverture
        translated = translated.strip() or None
        if translated:
            await cache.put(key, translated)
        return translated

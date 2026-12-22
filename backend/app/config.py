from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration lue depuis les variables d'environnement (ou un fichier .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    spotify_client_id: str
    spotify_client_secret: str
    spotify_redirect_uri: str
    # user-library-read : albums sauvegardés ; user-top-read : affinité (tri "ce que j'écoute le plus").
    # user-library-modify : ajouter un album à ta bibliothèque depuis l'onglet Culture.
    spotify_scopes: str = "user-library-read user-library-modify user-top-read"

    frontend_url: str = "http://127.0.0.1:3000"
    cors_origins: list[str] = []

    session_secret: str
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_secure: bool = True

    # Discogs : jeton personnel (Settings -> Developers sur discogs.com)
    discogs_token: str | None = None
    discogs_user_agent: str = "WaxMatch/0.1"
    discogs_currency: str = "EUR"
    discogs_cache_path: str | None = None  # fichier JSON pour garder les correspondances entre redémarrages
    discogs_min_interval: float = 1.1  # secondes entre deux requêtes (limite Discogs : 60/min)
    discogs_match_threshold: float = 80

    # Genres via les artistes Spotify : vides pour les apps en Development Mode depuis 2026,
    # et coûteux (une requête par artiste). Discogs fournit désormais genres et styles.
    spotify_artist_genres: bool = False

    # Apify (Vinted, Leboncoin) : console.apify.com -> Settings -> API & Integrations
    apify_token: str | None = None
    apify_max_items: int = 20  # annonces max par recherche et par plateforme (le coût en dépend)
    offers_cache_hours: float = 24
    # Catégorie « Vinyles » de Vinted (vinted.be/catalog/3041-vinyl-records) : seuls les disques sont cherchés.
    vinted_catalog_ids: list[int] = [3041]
    apify_concurrency: int = 1  # albums analysés en même temps lors d'un scan (2 runs Apify par album)

    # Géocodage des villes (Nominatim/OpenStreetMap exige un User-Agent identifiant l'application)
    geocoder_user_agent: str = "WaxMatch/0.1 (projet personnel)"

    # eBay (API officielle Browse) : developer.ebay.com -> Application Keys (Production)
    ebay_client_id: str | None = None
    ebay_client_secret: str | None = None

    # Onglet Culture : réponses Discogs/Wikipedia gardées N jours ; chroniques rédigées par Claude (optionnel)
    culture_cache_days: float = 30
    # MusicBrainz (gratuit, sans clé) : 1 requête par seconde au plus, avec un User-Agent qui identifie l'app.
    musicbrainz_enabled: bool = True
    musicbrainz_user_agent: str = "WaxMatch/0.1 ( https://github.com/guillaume-TMBRXX1/WaxMatch )"
    musicbrainz_min_interval: float = 1.1
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    # Traduction des biographies Discogs : DeepL (offre API Free) si une clé est donnée, sinon Claude.
    deepl_api_key: str | None = None
    translate_model: str | None = None  # modèle Claude pour traduire (par défaut : anthropic_model)

    # Fuseau horaire de l'utilisateur (compteurs journaliers, dates affichées)
    timezone: str = "Europe/Brussels"

    # PostgreSQL (Supabase, URL du "Session pooler"). Sans URL : tout reste en mémoire.
    database_url: str | None = None
    # Au-delà, la bibliothèque est rechargée depuis Spotify au lieu de la base.
    library_max_age_hours: int = 6

    # Garde-fous
    max_albums: int = 2000
    library_cache_ttl_seconds: int = 600


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]

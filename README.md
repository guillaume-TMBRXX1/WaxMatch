# WaxMatch

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/guillaume-TMBRXX1/WaxMatch/blob/main/notebook.ipynb)

Spotify-to-Vinyl Smart Matcher : ta bibliothèque Spotify associée aux meilleures offres de vinyles d'occasion.

- `frontend/` : site Next.js « Glass éditorial », déployé sur Vercel (voir `frontend/README.md`)
- `backend/` : API FastAPI (connexion Spotify, bibliothèque normalisée, puis recherche et scoring des offres)
- `notebook.ipynb` : lance l'API dans Google Colab derrière un tunnel HTTPS (mode d'emploi dans le notebook)
- `docs/ROADMAP.md` : feuille de route complète
- `docs/REVENTE.md` : plan de l'onglet « Revente » (achat-revente de vinyles)

## Endpoints disponibles

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/auth/login` | Redirige vers l'écran de consentement Spotify |
| GET | `/auth/callback` | Retour OAuth : échange le code, ouvre la session |
| GET | `/auth/me` | Profil Spotify connecté |
| POST | `/auth/logout` | Ferme la session |
| GET | `/library/albums` | Albums normalisés. `sort=added_at\|artist\|title\|release_year\|popularity\|genre`, `genre=` (genres et styles), `on_discogs=`, `include_singles=`, `refresh=` |
| GET | `/library/genres` | Genres et styles de la bibliothèque, avec le nombre d'albums |
| POST | `/discogs/enrich` | Lance en arrière-plan la recherche Discogs (genres, styles, fiche) des albums non traités |
| GET | `/discogs/enrich/status` | Avancée de la recherche Discogs |
| GET | `/discogs/albums/{spotify_id}` | Éditions vinyles d'un album et prix Discogs les plus bas (hors port) |
| GET / PUT | `/settings` | Réglages : ville (géocodée), pays, rayon de main propre, priorité du score, plateformes |
| GET | `/offers/albums/{spotify_id}` | Annonces Vinted, 2ememain, Leboncoin d'un album via Apify, filtrées et **classées par score** (prix livré, bonne affaire vs Discogs, proximité, confiance, fraîcheur). `platforms=`, `refresh=` |
| POST | `/offers/scan` | Analyse en arrière-plan les albums récents sans résultat en cache. `limit=` (coût estimé renvoyé) |
| GET | `/offers/scan/status` | Avancée de l'analyse en lot |
| POST | `/offers/references` | Récupère en arrière-plan le prix Discogs des albums qui ont des offres |
| GET | `/offers/best` | Meilleure annonce connue pour chaque album (`sort=deal\|score\|price`, `deal` = écart avec Discogs), sans coût |
| GET / PUT / DELETE | `/targets`, `/targets/{spotify_id}` | Prix cible par album : les annonces livrées en dessous sont signalées |
| GET / POST / DELETE | `/favorites` | Favoris et suivi de leur état |
| GET / PUT | `/resale/settings` | Réglages de la revente (marge et rendement minimum, achat maximum, plateformes, plafond Apify) |
| POST | `/resale/watchlist/build` | Construit la liste de surveillance (vinyles les plus demandés sur Discogs) |
| POST | `/resale/scan` | Cherche des annonces pour les disques surveillés et calcule la marge de revente sur Vinted |
| POST | `/resale/sweep` | Balayage large : dernières annonces par style, comparées à toute la liste, puis vérification des meilleures |
| POST | `/resale/opportunities/{key}/decision` | Tri : garder (👍), écarter (👎, avec raison) ou annuler |
| GET | `/resale/opportunities?view=a_trier\|gardees\|disparues\|ecartees`, `/resale/stats`, `/resale/status` | Opportunités (avec le détail du calcul et les annonces comparables), journal, avancée |
| GET | `/culture/albums/{spotify_id}` | Histoire d'un album : label (et ses artistes phares), artiste, membres, crédits par catégorie, pistes, « fils à tirer » vers d'autres disques, comparés à ta bibliothèque, plus les repères MusicBrainz (première sortie, studios et dates des sessions, qui joue quoi, reprises et samples, listes de référence, article Wikipedia de l'album) (Discogs + MusicBrainz + Wikipedia, gratuit, gardé 30 jours). Biographies et histoires de labels traduites en français (`DEEPL_API_KEY`, sinon Claude), une fois par texte |
| POST | `/culture/albums/{spotify_id}/text` | Chronique rédigée par Claude à partir des seuls faits de la fiche (`ANTHROPIC_API_KEY`, gardée ensuite) |
| GET | `/culture/search?q=` | Cherche n'importe quel album sur Discogs ; ceux de ta bibliothèque sont signalés. Sa fiche s'ouvre avec `/culture/albums/m{id}` (master) ou `r{id}` (édition) |
| GET | `/culture/albums/{id}/spotify` | Versions Spotify d'un album hors bibliothèque, la plus ressemblante d'abord |
| POST | `/culture/spotify/{album_id}/save` | Ajoute l'album à ta bibliothèque Spotify (droit `user-library-modify` : se reconnecter une fois) |
| GET | `/culture/artists/{id}`, `/culture/labels/{id}`, `/culture/status` | Fiches artiste (bio, groupes, discographie, crédits) et label (histoire, sous-labels, artistes) |
| GET | `/health` | Contrôle de santé : état de la base, nombre d'utilisateurs et de correspondances Discogs |

Base de données : PostgreSQL/Supabase via `DATABASE_URL` (migrations appliquées automatiquement au démarrage, depuis `backend/app/migrations/`). Tests sur une vraie base : `TEST_DATABASE_URL=postgresql://… pytest`.

Lancement (Colab ou Railway) : `uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000`, depuis `backend/`.

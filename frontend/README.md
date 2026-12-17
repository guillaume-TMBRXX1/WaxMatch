# WaxMatch — site (Next.js)

Interface « Glass éditorial » de WaxMatch : accueil, bibliothèque, bonnes affaires, fiche album, réglages.

- Le navigateur ne parle qu'au site : `app/api/[...path]/route.ts` relaie les appels vers l'API FastAPI
  (`BACKEND_URL`, variable serveur). Le cookie de session reste donc sur le domaine du site.
- Système de design : `app/globals.css` (tokens sur `:root`, mode sombre via `html[data-theme]`).

## Déploiement Vercel
- *Root Directory* : `frontend`
- Variable d'environnement : `BACKEND_URL` = adresse de l'API (ngrok pendant la phase Colab, puis Railway)

## Installer sur iPhone (app de l'écran d'accueil)
1. Ouvre le site dans **Safari**, touche **Partager**, puis **Sur l'écran d'accueil**.
2. Lance WaxMatch depuis son icône : plein écran, sans barre d'adresse.
3. **Connecter Spotify** ouvre Spotify dans une fenêtre iOS. Une fois connecté, touche **OK** en haut :
   l'app récupère la session toute seule (appairage, voir `lib/pwa.ts` et `backend/app/pairing.py`).

- Manifeste : `app/manifest.ts` ; icônes : `public/icons/`.
- Encoche et barre d'accueil : variables `--safe-top` et `--safe-bottom` dans `app/globals.css`.

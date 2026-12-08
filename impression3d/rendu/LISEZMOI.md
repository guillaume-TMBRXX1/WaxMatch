# Rendus 3D

Rendus PNG des pièces, faits avec three.js dans Chromium (Playwright).

```bash
cd impression3d/rendu
npm install three@0.170.0 playwright
python3 assemblage.py
ln -sfn ../sortie sortie
node shot.js scenes.json
```

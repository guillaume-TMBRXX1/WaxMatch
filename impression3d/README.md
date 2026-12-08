# WaxCode : des disques imprimés en 3D qui contiennent leur musique

Chaque disque porte sa mélodie gravée dans sa matière : des trous qui laissent passer la lumière, ou des aimants cachés. Un lecteur adapté le lit physiquement, sans puce NFC ni téléchargement.

Ce que le disque stocke, c'est une **partition** (hauteur et durée de chaque note), pas un enregistrement. Le lecteur la joue avec un synthétiseur. À la résolution d'une imprimante à filament (environ 0,5 bit/mm²), c'est ce qui tient sur un disque.

## Les modèles

| Modèle | Fichier | Lecture | Capacité | Impression |
|---|---|---|---|---|
| **Disque optique 45 tours** | `disque_optique_45t.stl` | Spirale avec sillon de guidage, comme un vinyle. Une tête optique suit le sillon. | 241 notes (≈ 2 à 3 min de mélodie) | Ø175 × 2 mm, PLA **noir** (opaque aux infrarouges) |
| **Disque optique mini** | `disque_optique_mini.stl` | Même format, se lit sur la même platine | 80 notes (≈ 50 s) | Ø120 × 2 mm, PLA noir. Bon premier essai. |
| **Disque magnétique boucle** | `disque_magnetique_boucle.stl` | 36 cases sur un tour, jouées en temps réel (une case = un temps), comme une boîte à musique | Boucle de 36 temps | Ø125 × 3,6 mm, avec une **pause** pour poser les aimants, qui restent invisibles |

Les lecteurs (`sortie/lecteurs/`) :

| Pièce | Rôle |
|---|---|
| `socle_optique.stl` | Platine 220 × 190 mm : moteur 28BYJ-48 dessous, potence des deux tiges de guidage, 7 trous pour les LED IR |
| `barre_lumineuse.stl` | Boîte creuse posée sur les LED. Imprimée en PLA **naturel**, elle sert de diffuseur sous le disque. |
| `chariot.stl` | Glisse sur deux tiges Ø4. Une pointe libre suit le sillon et trois fibres optiques lisent les trous. La tête reste toujours radiale, comme sur une platine à bras tangentiel. |
| `moyeu_optique.stl`, `moyeu_magnetique.stl` | Entraînement par l'axe en D du moteur, avec centreur et ergot (le disque ne glisse pas) |
| `socle_magnetique.stl` | Socle 150 × 150 mm avec une rangée de 7 logements pour capteurs à effet Hall couchés |

Aperçus : `sortie/demo/*.png` (vues de dessus, rendus 3D) et `sortie/lecteurs/*.png`. Pour écouter le résultat avant d'imprimer : `*_ecoute.mp3`, ou le fichier `.mid`.

## Graver un son

```bash
pip install -r requirements.txt
python fabriquer.py mon_son.flac --titre "Mon titre"
python fabriquer.py mon_son.flac --debut 45 --duree 60   # un extrait
```

Sortie dans `sortie/<titre>/` : un STL par disque, aperçus, écoute MP3, MIDI et `fiche.json` (capacité, notes gravées, réglage de pause du disque magnétique).

La transcription garde la **mélodie dominante** (une note à la fois). Elle est fidèle sur une voix ou un instrument seul. Sur un morceau mixé, l'accompagnement la perturbe : il vaut mieux choisir un passage où la mélodie domine, ou fournir une piste isolée (voix seule, stem). Si la mélodie dépasse la capacité du disque, la gravure s'arrête à la dernière note entière qui tient.

## Fabrication

### Disque optique

- Imprimante à filament, buse 0,4 mm, couches de 0,2 mm, **PLA noir mat**. Les parois entre les rangs de trous font 0,65 mm : laisse le remplissage des petits interstices (gap fill) activé.
- Imprime le disque à plat, face gravée vers le haut. Les trous traversent le disque, et le sillon est creusé dans les 0,7 mm du dessus.
- Matériel du lecteur : 2 tiges Ø4 × 110 mm (acier ou carbone), une corde à piano Ø0,8 mm × 25 mm pour la pointe (elle tombe dans le sillon par son propre poids), 3 fibres optiques plastique Ø1 mm, 3 phototransistors IR, 7 LED IR 940 nm (Ø5), un moteur 28BYJ-48 avec sa carte ULN2003, un ESP32, un mini ampli (MAX98357A ou PAM8302) et un haut-parleur.
- Fibres : elles entrent par le dessus du chariot et sortent à 0,4 mm au-dessus du disque. Les phototransistors se collent à l'autre bout (sur le chariot ou sur une petite carte à côté).

### Disque magnétique

- Pause à **z = 2,8 mm** (fiche.json) : à cette couche, glisse un aimant néodyme Ø3 × 2 mm dans chaque logement, **toujours la même face vers le haut**. Vérifie avec un capteur ou un aimant témoin avant de relancer.
- Le dessus est décoré de faux microsillons : de l'extérieur, c'est un petit vinyle noir.
- Lecteur : 7 capteurs A3144 (ou équivalent unipolaire), couchés face marquée vers le haut, pattes repliées dans les fentes.

## Micrologiciel

- `firmware/lecteur_optique/` : ESP32. Il lit l'horloge et les bits A et B, décode le flux et met les notes en mémoire. Il règle la vitesse du moteur pour garder quelques notes d'avance, si bien que le disque tourne au rythme du morceau.
- `firmware/lecteur_magnetique/` : ESP32. Chaque passage d'aimant d'horloge joue une case, et un potentiomètre règle le tempo.
- `firmware/test/run_test.py` : compile le décodeur C++ sur PC et vérifie qu'il relit exactement ce que l'encodeur grave, et qu'un bit corrompu est détecté.

Le format des données est décrit dans [FORMAT.md](FORMAT.md).

## État du projet

Les fichiers sont générés et vérifiés en logiciel : maillages étanches, aller-retour encodage/décodage identique, transcription testée sur un FLAC de synthèse (62 notes sur 62). **Rien n'a encore été imprimé ni monté.** Les points à valider au premier prototype :

1. Les trous de 0,9 × 1,2 mm sortent-ils propres sur ton imprimante ? Si non, augmenter `hole_r` et `turn_pitch` dans `OpticalDiscSpec`.
2. Le contraste optique : régler `THRESHOLD_HI` et `THRESHOLD_LO` (le croquis affiche l'état sur le port série).
3. Le glissement du chariot : les tiges doivent être propres, et une goutte d'huile fine aide.
4. Le jeu de l'axe du moteur dans le moyeu (logement en D de 3,2 mm entre méplats).

Tous les modèles sont paramétriques : diamètre, pas de spirale, taille des trous, nombre de cases et rayons des pistes magnétiques se règlent dans `waxcode/models.py`. Avec une imprimante résine, des trous de 0,4 mm multiplient la capacité par 4 ou 5 environ (il faut alors adapter la tête de lecture).

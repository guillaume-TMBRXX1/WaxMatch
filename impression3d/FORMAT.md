# Formats WaxCode

## WaxCode-S : disques optiques en spirale

### Géométrie

La spirale part du bord et va vers le centre, comme un vinyle. Le disque tourne dans le **sens horaire** vu de dessus. Chaque tour de spirale porte, de l'extérieur vers l'intérieur :

| Élément | Décalage radial depuis le sillon | Taille |
|---|---|---|
| Sillon de guidage | 0 | 1,0 mm de large, 0,7 mm de profondeur |
| Rang horloge : un trou par case | −1,6 mm | 0,9 (radial) × 1,2 (tangentiel) mm |
| Rang A : trou = bit 1 | −3,2 mm | idem |
| Rang B : trou = bit 1 | −4,8 mm | idem |

Les tours sont espacés de 6,4 mm et les cases de 2,4 mm (mesurés sur le rang B). Le sillon commence par une amorce d'un demi-tour depuis le bord. Après les données, il descend en un demi-tour vers un **sillon fermé** circulaire, où la pointe tourne en rond.

### Tête de lecture

La pointe est dans le sillon. Les trois fibres sont alignées radialement, mais décalées le long de la piste d'une case exactement :

- horloge : en face de la pointe ;
- A : 2,4 mm en amont, elle voit la case k+1 quand l'horloge voit la case k ;
- B : 2,4 mm en aval, elle voit la case k−1.

Ce décalage écarte les fibres de 1 mm sans changer le pas des rangs. Le décodeur remet les bits dans l'ordre (`WaxDecoderS::pushClock`). La vitesse du disque n'a pas d'importance, puisque l'horloge est gravée.

### Flux

```
amorce   12 cases « 00 » (horloge seule)
synchro   8 cases « 11 » puis 1 case « 01 »
données  bits lus deux par deux (A puis B), poids fort en premier :
   version      4 bits  = 1
   tic          8 bits  durée d'un tic en unités de 4 ms
   note_base    7 bits  note MIDI du code 1 moins 1
   n            12 bits nombre d'événements
   n × événement 9 bits :
        hauteur 6 bits  0 = silence, 1..62 = note_base + code, 63 = prolonge la note précédente
        durée   3 bits  index dans [1, 2, 3, 4, 6, 8, 12, 16] tics
   CRC          16 bits CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) sur tous les bits précédents
reste    horloge seule jusqu'à la fin de la spirale
```

Une note plus longue que 16 tics est découpée en événements « 63 ». Le tic vaut une double croche du tempo détecté.

## WaxCode-L : disque magnétique en boucle

36 cases à 10° d'écart. Elles défilent sous les capteurs dans le sens trigonométrique du repère du disque, puisque le disque tourne en sens horaire. Les aimants sont posés pôle repère vers le haut.

| Piste | Rayon | Contenu |
|---|---|---|
| Départ | 24 mm | un aimant à la case 0 |
| Bit 4 … bit 0 | 29, 34, 39, 44, 49 mm | aimant = 1 |
| Horloge | 54 mm | un aimant par case |

Codes sur 5 bits :

| Code | Effet |
|---|---|
| 0 | Tenue : on garde l'état en cours, son ou silence. C'est le code le plus fréquent, et il ne demande aucun aimant. |
| 1..30 | Note MIDI 54 + code, de sol 3 à do 6 |
| 31 | Silence |

Le tempo vient de la vitesse de rotation : 36 cases par tour, donc 250 ms par case ≈ 6,7 tr/min.

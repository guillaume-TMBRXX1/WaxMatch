// Test sur PC : g++ -std=c++17 -I../lecteur_optique test_decoder.cpp -o t && ./t vecteur.txt
// vecteur.txt : une ligne par passage d'horloge « a b » (ce que voient les fibres).
#include <cstdio>
#include "waxcode_decoder.h"

int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "r");
  if (!f) return 2;
  WaxDecoderS d;
  WaxEvent e;
  int a, b;
  while (fscanf(f, "%d %d", &a, &b) == 2)
    if (d.pushClock(a, b, e)) printf("%d %d\n", e.pitch, e.ticks);
  printf("tick=%d base=%d n=%d crc=%s\n", d.tickMs, d.baseNote, d.nEvents, d.crcOk() ? "ok" : "FAUX");
  return d.crcOk() ? 0 : 1;
}

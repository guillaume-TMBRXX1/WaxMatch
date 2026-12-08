// Platine optique WaxCode-S — ESP32 (Arduino core 3.x)
//
// Matériel : 3 phototransistors IR au bout des fibres (horloge, A, B), 7 LED IR
// dans la barre lumineuse, moteur 28BYJ-48 + carte ULN2003, haut-parleur via un
// petit ampli (ou buzzer passif) sur SPEAKER_PIN.
//
// Le disque tourne à vitesse réglée pour que la lecture garde quelques notes
// d'avance sur la musique : il tourne donc au rythme du morceau, comme un vinyle.

#include "waxcode_decoder.h"

const int PIN_CLOCK = 34, PIN_A = 35, PIN_B = 32;  // entrées analogiques
const int MOTOR[4] = {19, 18, 5, 17};               // IN1..IN4 de l'ULN2003
const int SPEAKER_PIN = 25;
const int THRESHOLD_HI = 2300, THRESHOLD_LO = 1700;  // à régler : lumière = valeur haute

WaxDecoderS decoder;
WaxEvent queue[64];
volatile uint8_t qHead = 0, qTail = 0;

uint8_t qSize() { return (uint8_t)(qHead - qTail) & 63; }

// --- lecture : détecteur à hystérésis, échantillonné en continu --------------
bool clockHigh = false, aSeen = false, bSeen = false;

void pollSensors() {
  int c = analogRead(PIN_CLOCK);
  if (!clockHigh && c > THRESHOLD_HI) {
    clockHigh = true;
    aSeen = bSeen = false;
  }
  if (clockHigh) {  // A et B : « vu » si la lumière passe pendant le trou d'horloge
    aSeen |= analogRead(PIN_A) > THRESHOLD_HI;
    bSeen |= analogRead(PIN_B) > THRESHOLD_HI;
  }
  if (clockHigh && c < THRESHOLD_LO) {
    clockHigh = false;
    WaxEvent e;
    if (decoder.pushClock(aSeen, bSeen, e) && qSize() < 63) {
      queue[qHead & 63] = e;
      qHead++;
    }
  }
}

// --- moteur : vitesse asservie au nombre de notes d'avance -------------------
const uint8_t HALF_STEPS[8] = {0b1000, 0b1100, 0b0100, 0b0110, 0b0010, 0b0011, 0b0001, 0b1001};
uint8_t phase = 0;
uint32_t lastStepUs = 0;
bool motorOn = true;

void stepMotor() {
  if (!motorOn) return;
  uint8_t ahead = qSize();
  // 4096 demi-pas par tour : 1 ms/pas ≈ 15 tr/min, 6 ms/pas ≈ 2,4 tr/min
  uint32_t periodUs = decoder.state == WaxDecoderS::SEEK_SYNC ? 1500
                      : ahead < 6 ? 1200 : ahead > 20 ? 0 : 1500 + (ahead - 6) * 350;
  if (periodUs == 0) return;  // assez d'avance : on attend
  uint32_t now = micros();
  if (now - lastStepUs < periodUs) return;
  lastStepUs = now;
  phase = (phase + 7) & 7;  // sens horaire vu de dessus
  for (int i = 0; i < 4; i++) digitalWrite(MOTOR[i], (HALF_STEPS[phase] >> (3 - i)) & 1);
}

// --- lecture musicale ----------------------------------------------------------
uint32_t noteEndMs = 0;
uint8_t lastPitch = 0;

float midiToHz(int m) { return 440.0f * powf(2.0f, (m - 69) / 12.0f); }

void playNext() {
  if (millis() < noteEndMs || qSize() == 0) return;
  WaxEvent e = queue[qTail & 63];
  qTail++;
  if (e.pitch == 0) {
    ledcWriteTone(SPEAKER_PIN, 0);
    lastPitch = 0;
  } else if (e.pitch != 63) {
    ledcWriteTone(SPEAKER_PIN, midiToHz(decoder.baseNote + e.pitch - 1));
    lastPitch = e.pitch;
  }  // 63 : la note continue
  noteEndMs = millis() + (uint32_t)e.ticks * decoder.tickMs;
}

void setup() {
  Serial.begin(115200);
  for (int p : MOTOR) pinMode(p, OUTPUT);
  ledcAttach(SPEAKER_PIN, 2000, 10);
  ledcWriteTone(SPEAKER_PIN, 0);
  analogReadResolution(12);
}

void loop() {
  pollSensors();
  stepMotor();
  if (decoder.tickMs) playNext();
  static WaxDecoderS::State shown = WaxDecoderS::SEEK_SYNC;
  if (decoder.state != shown) {
    shown = decoder.state;
    Serial.printf("état %d, tic %u ms, base %u, %u événements\n", shown, decoder.tickMs, decoder.baseNote,
                  decoder.nEvents);
  }
  if (decoder.state == WaxDecoderS::DONE || decoder.state == WaxDecoderS::ERROR) {
    motorOn = false;  // fin du disque : la tête est dans le sillon fermé
    if (decoder.state == WaxDecoderS::ERROR && qSize() == 0 && millis() > noteEndMs) {
      ledcWriteTone(SPEAKER_PIN, 220);  // bip d'erreur de lecture
      delay(400);
      ledcWriteTone(SPEAKER_PIN, 0);
      decoder.state = WaxDecoderS::DONE;
    }
  }
}

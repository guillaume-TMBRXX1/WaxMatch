// Socle magnétique WaxCode-L — ESP32 (Arduino core 3.x)
//
// 7 capteurs à effet Hall numériques (A3144 ou équivalent, sortie à 0 devant un
// aimant) : départ, 5 bits, horloge. Une case = un temps : le disque se joue en
// temps réel, comme une boîte à musique. Un potentiomètre règle le tempo.

const int PIN_INDEX = 13;
const int PIN_DATA[5] = {14, 27, 26, 33, 32};  // bit 4 (rayon 29 mm) ... bit 0 (rayon 49 mm)
const int PIN_CLOCK = 4;
const int MOTOR[4] = {19, 18, 5, 17};
const int SPEAKER_PIN = 25;
const int PIN_TEMPO = 34;  // potentiomètre
const int LOOP_BASE = 54;  // code 1 = MIDI 55

const uint8_t HALF_STEPS[8] = {0b1000, 0b1100, 0b0100, 0b0110, 0b0010, 0b0011, 0b0001, 0b1001};
uint8_t phase = 0;
uint32_t lastStepUs = 0;
bool clockActive = false;
uint8_t seen = 0;
int slot = -1;

float midiToHz(int m) { return 440.0f * powf(2.0f, (m - 69) / 12.0f); }

void setup() {
  Serial.begin(115200);
  for (int p : MOTOR) pinMode(p, OUTPUT);
  for (int p : PIN_DATA) pinMode(p, INPUT_PULLUP);
  pinMode(PIN_INDEX, INPUT_PULLUP);
  pinMode(PIN_CLOCK, INPUT_PULLUP);
  ledcAttach(SPEAKER_PIN, 2000, 10);
  ledcWriteTone(SPEAKER_PIN, 0);
}

void playCode(uint8_t code) {
  if (code == 0) return;  // tenue
  if (code == 31) ledcWriteTone(SPEAKER_PIN, 0);
  else ledcWriteTone(SPEAKER_PIN, midiToHz(LOOP_BASE + code));
}

void loop() {
  // tempo : 36 cases par tour ; 1 à 6 ms par demi-pas ≈ 2,4 à 15 tr/min
  uint32_t periodUs = map(analogRead(PIN_TEMPO), 0, 4095, 6000, 1000);
  uint32_t now = micros();
  if (now - lastStepUs >= periodUs) {
    lastStepUs = now;
    phase = (phase + 7) & 7;
    for (int i = 0; i < 4; i++) digitalWrite(MOTOR[i], (HALF_STEPS[phase] >> (3 - i)) & 1);
  }

  bool c = digitalRead(PIN_CLOCK) == LOW;
  if (c) {  // pendant le passage de l'aimant d'horloge, on cumule ce que voient les autres
    if (!clockActive) seen = 0;
    for (int i = 0; i < 5; i++) seen |= (digitalRead(PIN_DATA[i]) == LOW) << (4 - i);
    if (digitalRead(PIN_INDEX) == LOW) seen |= 0x80;
  }
  if (clockActive && !c) {  // fin du passage : la case est lue
    slot = (seen & 0x80) ? 0 : slot + 1;
    playCode(seen & 31);
    Serial.printf("case %d code %d\n", slot, seen & 31);
  }
  clockActive = c;
}

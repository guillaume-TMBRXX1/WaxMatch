// Décodeur WaxCode-S, sans dépendance Arduino (testé sur PC : firmware/test).
//
// À chaque passage d'un trou d'horloge, on donne au décodeur ce qu'ont vu les
// fibres A et B pendant ce passage. La fibre A est placée une case en avance
// (elle voit la case k+1 quand l'horloge voit la case k), la fibre B une case en
// retard (case k-1) : le décodeur remet les bits dans l'ordre.
#pragma once
#include <stdint.h>

struct WaxEvent {
  uint8_t pitch;  // 0 = silence, 1..62 = note, 63 = prolonge la précédente
  uint8_t ticks;
};

class WaxDecoderS {
 public:
  enum State { SEEK_SYNC, HEADER, EVENTS, CRC, DONE, ERROR };
  static constexpr uint8_t DURATIONS[8] = {1, 2, 3, 4, 6, 8, 12, 16};

  State state = SEEK_SYNC;
  uint16_t tickMs = 0;
  uint8_t baseNote = 0;
  uint16_t nEvents = 0;
  uint16_t eventsRead = 0;

  // Appelé à chaque case d'horloge. Renvoie true si un événement est prêt (out).
  bool pushClock(bool aSeen, bool bSeen, WaxEvent &out) {
    // A arrive deux cases avant B pour une même case du disque.
    aHist_[pulses_ % 3] = aSeen;
    bool ready = false;
    if (pulses_ >= 2) {
      bool a = aHist_[(pulses_ - 2) % 3];  // A de la case k-1, vu au passage k-2
      ready = pushSlot(a, bSeen, out);      // B vu maintenant = case k-1
    }
    pulses_++;
    return ready;
  }

  // Une case complète (bits A et B), dans l'ordre du disque.
  bool pushSlot(bool a, bool b, WaxEvent &out) {
    if (state == SEEK_SYNC) {
      // synchro : 8 cases « 11 » puis « 01 »
      if (a && b) {
        run_ = run_ < 255 ? run_ + 1 : run_;
      } else {
        if (!a && b && run_ >= 8) startPayload();
        run_ = 0;
      }
      return false;
    }
    // 9 bits par événement : deux bits consécutifs ne peuvent pas finir chacun un événement
    bool r1 = pushBit(a, out);
    bool r2 = pushBit(b, out);
    return r1 || r2;
  }

  bool crcOk() const { return state == DONE; }

 private:
  uint32_t pulses_ = 0;
  bool aHist_[3] = {false, false, false};
  uint8_t run_ = 0;
  uint32_t acc_ = 0;
  uint8_t accBits_ = 0;
  uint16_t crc_ = 0xFFFF;
  uint8_t hdrField_ = 0;

  void startPayload() {
    state = HEADER;
    acc_ = 0;
    accBits_ = 0;
    crc_ = 0xFFFF;
    hdrField_ = 0;
    eventsRead = 0;
  }

  void crcBit(bool bit) {
    bool top = (crc_ >> 15) & 1;
    crc_ = (uint16_t)(crc_ << 1);
    if (top ^ bit) crc_ ^= 0x1021;
  }

  bool take(bool bit, uint8_t width, uint32_t &value) {
    acc_ = (acc_ << 1) | (bit ? 1 : 0);
    if (++accBits_ < width) return false;
    value = acc_;
    acc_ = 0;
    accBits_ = 0;
    return true;
  }

  bool pushBit(bool bit, WaxEvent &out) {
    uint32_t v;
    switch (state) {
      case HEADER: {
        static const uint8_t widths[4] = {4, 8, 7, 12};
        crcBit(bit);
        if (!take(bit, widths[hdrField_], v)) return false;
        if (hdrField_ == 0 && v != 1) { state = ERROR; return false; }
        if (hdrField_ == 1) tickMs = (uint16_t)(v * 4);
        if (hdrField_ == 2) baseNote = (uint8_t)v;
        if (hdrField_ == 3) { nEvents = (uint16_t)v; state = nEvents ? EVENTS : CRC; }
        hdrField_++;
        return false;
      }
      case EVENTS:
        crcBit(bit);
        if (!take(bit, 9, v)) return false;
        out.pitch = (uint8_t)(v >> 3);
        out.ticks = DURATIONS[v & 7];
        if (++eventsRead == nEvents) state = CRC;
        return true;
      case CRC: {
        uint16_t expected = crc_;
        if (!take(bit, 16, v)) return false;
        state = (v == expected) ? DONE : ERROR;
        return false;
      }
      default:
        return false;
    }
  }
};

constexpr uint8_t WaxDecoderS::DURATIONS[8];

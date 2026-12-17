"use client";

/**
 * App installée sur l'écran d'accueil (iPhone surtout).
 *
 * iOS ouvre la page de Spotify dans une fenêtre à part qui ne partage pas toujours les cookies de
 * l'app : la session ouverte au retour peut y rester coincée. L'app tire donc un secret
 * d'appairage, le passe à /auth/login, puis récupère la session avec /auth/claim
 * (voir backend/app/pairing.py).
 */

const PAIR_KEY = "waxmatch-pair";
const PAIR_TTL_MS = 10 * 60 * 1000; // comme côté API

export function isStandalone(): boolean {
  if (typeof window === "undefined") return false;
  const iosStandalone = (navigator as Navigator & { standalone?: boolean }).standalone === true;
  return iosStandalone || window.matchMedia("(display-mode: standalone)").matches;
}

function randomPair(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** Adresse de connexion Spotify : avec un appairage quand le site tourne en app installée. */
export function startLogin(): string {
  if (!isStandalone()) return "/api/auth/login";
  const pair = randomPair();
  try {
    localStorage.setItem(PAIR_KEY, JSON.stringify({ pair, at: Date.now() }));
  } catch {
    return "/api/auth/login"; // stockage indisponible : connexion classique
  }
  return `/api/auth/login?pair=${pair}`;
}

export function pendingPair(): string | null {
  try {
    const raw = localStorage.getItem(PAIR_KEY);
    if (!raw) return null;
    const { pair, at } = JSON.parse(raw) as { pair: string; at: number };
    if (Date.now() - at > PAIR_TTL_MS) {
      localStorage.removeItem(PAIR_KEY);
      return null;
    }
    return pair;
  } catch {
    return null;
  }
}

export function clearPair() {
  try {
    localStorage.removeItem(PAIR_KEY);
  } catch {
    /* rien à nettoyer */
  }
}

"use client";

import { useEffect } from "react";
import { clearPair, isStandalone, pendingPair } from "@/lib/pwa";

const POLL_MS = 2000;

/**
 * Dans l'app installée, après « Connecter Spotify » : récupère la session ouverte dans la fenêtre
 * Spotify dès qu'elle existe, puis recharge la page. Ne fait rien dans un navigateur ordinaire.
 */
export function PairingWatcher() {
  useEffect(() => {
    if (!isStandalone() || !pendingPair()) return;
    let stopped = false;
    let busy = false;

    async function done() {
      stopped = true;
      clearPair();
      window.location.replace(window.location.pathname === "/connexion" ? "/" : window.location.href);
    }

    async function check() {
      const pair = pendingPair();
      if (stopped || busy || document.visibilityState !== "visible") return;
      if (!pair) {
        stopped = true;
        return;
      }
      busy = true;
      try {
        const r = await fetch("/api/auth/claim", {
          method: "POST",
          credentials: "include",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ pair }),
        });
        if (r.ok && (await r.json()).connected) return done();
        // Fenêtre Spotify qui partage les cookies de l'app : la session est déjà là.
        const me = await fetch("/api/auth/me", { credentials: "include" });
        if (me.ok) return done();
      } catch {
        /* API injoignable : on réessaie au prochain tour */
      } finally {
        busy = false;
      }
    }

    void check();
    const timer = window.setInterval(check, POLL_MS);
    document.addEventListener("visibilitychange", check);
    return () => {
      stopped = true;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, []);

  return null;
}

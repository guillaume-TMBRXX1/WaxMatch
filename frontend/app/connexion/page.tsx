"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { isStandalone } from "@/lib/pwa";

/** Retour de Spotify quand la connexion a été lancée depuis l'app installée sur l'iPhone. */
export default function ConnexionPage() {
  const [inApp, setInApp] = useState<boolean | null>(null);
  useEffect(() => setInApp(isStandalone()), []);

  if (inApp === null) return null;
  return (
    <section className="page-head">
      <div className="state glass">
        <span className="label">Spotify</span>
        {inApp ? (
          <>
            <h2>Connexion en cours…</h2>
            <p className="subtitle" style={{ margin: 0 }}>
              WaxMatch récupère ta session, la page va se recharger.
            </p>
          </>
        ) : (
          <>
            <h2>Connexion réussie</h2>
            <p className="subtitle" style={{ margin: 0, maxWidth: "46ch" }}>
              Touche « OK » en haut de cette fenêtre pour revenir dans l&apos;app WaxMatch : ta bibliothèque
              s&apos;y chargera toute seule.
            </p>
            <Link className="btn-secondary" href="/">
              Continuer dans Safari
            </Link>
          </>
        )}
      </div>
    </section>
  );
}

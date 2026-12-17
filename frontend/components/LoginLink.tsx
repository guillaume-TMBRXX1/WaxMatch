"use client";

import { startLogin } from "@/lib/pwa";

/** Lien « Connecter Spotify » : ajoute l'appairage quand le site tourne en app installée. */
export function LoginLink({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <a
      className={className}
      href="/api/auth/login"
      onClick={(e) => {
        e.preventDefault();
        window.location.href = startLogin();
      }}
    >
      {children}
    </a>
  );
}

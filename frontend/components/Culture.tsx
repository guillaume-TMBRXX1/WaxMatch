"use client";

import Link from "next/link";
import { useState } from "react";
import type { CultureRef, CultureWork, Wiki } from "@/lib/types";

/** Recherche Spotify d'un disque que tu n'as pas encore. */
export function spotifySearch(query: string) {
  return `https://open.spotify.com/search/${encodeURIComponent(query)}`;
}

/** Lien vers la fiche Culture d'un artiste ou d'un label (texte simple si Discogs n'a pas d'identifiant). */
export function RefLink({ item }: { item: CultureRef }) {
  if (!item.id) return <span>{item.name}</span>;
  const href = item.kind === "label" ? `/culture/label/${item.id}` : `/culture/artiste/${item.id}`;
  return (
    <Link className="ref-link" href={href}>
      {item.name}
    </Link>
  );
}

export function RefList({ items }: { items: CultureRef[] }) {
  return (
    <span className="cluster" style={{ gap: 6 }}>
      {items.map((r) => (
        <span key={`${r.kind}-${r.id ?? r.name}`} className="pill">
          <RefLink item={r} />
          {r.active === false && <span style={{ color: "var(--ink-3)" }}>ancien</span>}
          {r.in_library > 0 && <span title="Albums dans ta bibliothèque">♪ {r.in_library}</span>}
        </span>
      ))}
    </span>
  );
}

/** Un disque cité : ouvre sa fiche s'il est dans ta bibliothèque, sinon propose Discogs et Spotify. */
export function WorkItem({ work }: { work: CultureWork }) {
  const label = work.title ? `${work.artist} — ${work.title}` : work.artist;
  const target = work.spotify_id ?? work.fiche;
  return (
    <li>
      {target ? (
        <Link className="ref-link" href={`/culture/album/${target}`} style={{ fontWeight: work.in_library ? 700 : 600 }}>
          {label}
        </Link>
      ) : (
        <span style={{ fontWeight: 600 }}>{label}</span>
      )}
      {work.year && <span style={{ color: "var(--ink-2)" }}>{work.year}</span>}
      {work.role && work.role !== "Main" && <span className="pill">{work.role}</span>}
      {work.in_library ? (
        <span className="pill premium">Dans ta bibliothèque</span>
      ) : work.artist_in_library ? (
        <span className="pill">Artiste que tu écoutes</span>
      ) : null}
      {!work.in_library && (
        <span className="cluster" style={{ gap: 10, fontSize: 13 }}>
          <a className="ref-link" href={spotifySearch(label)} target="_blank" rel="noopener noreferrer">
            Écouter
          </a>
          {work.discogs_url && (
            <a className="ref-link" href={work.discogs_url} target="_blank" rel="noopener noreferrer">
              Discogs
            </a>
          )}
        </span>
      )}
    </li>
  );
}

export function WorkList({ works }: { works: CultureWork[] }) {
  if (works.length === 0) return null;
  return (
    <ul className="work-list">
      {works.map((w, i) => (
        <WorkItem key={`${w.artist}-${w.title}-${i}`} work={w} />
      ))}
    </ul>
  );
}

/** Texte en paragraphes ; les lignes « ## Titre » deviennent des intertitres. */
export function Prose({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}|\n(?=## )/).map((b) => b.trim()).filter(Boolean);
  return (
    <div className="prose">
      {blocks.map((b, i) => {
        if (b.startsWith("## ")) {
          const [title, ...rest] = b.split("\n");
          return (
            <div key={i}>
              <h3>{title.replace(/^##\s*/, "")}</h3>
              {rest.length > 0 && <p>{rest.join(" ")}</p>}
            </div>
          );
        }
        return <p key={i}>{b.replace(/\n/g, " ")}</p>;
      })}
    </div>
  );
}

export function WikiBlock({ wiki }: { wiki: Wiki | null }) {
  if (!wiki) return null;
  return (
    <div className="panel">
      <span className="label">Wikipedia{wiki.lang !== "fr" ? ` (${wiki.lang})` : ""}</span>
      <p style={{ margin: "8px 0", lineHeight: 1.6, maxWidth: "68ch" }}>{wiki.extract}</p>
      <a className="ref-link" href={wiki.url} target="_blank" rel="noopener noreferrer" style={{ fontSize: 13 }}>
        Lire l&apos;article
      </a>
    </div>
  );
}

/** Biographie Discogs, en français si une traduction existe (original à un clic), repliée si longue. */
export function Bio({
  text,
  translated,
  title = "Biographie Discogs",
}: {
  text: string;
  translated?: string | null;
  title?: string;
}) {
  const [open, setOpen] = useState(false);
  const [original, setOriginal] = useState(false);
  if (!text) return null;
  const current = translated && !original ? translated : text;
  const long = current.length > 600;
  const shown = long && !open ? `${current.slice(0, 480).replace(/\s+\S*$/, "")}…` : current;
  return (
    <div className="panel">
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        <span className="label">{title}</span>
        {translated && (
          <button
            type="button"
            className="ref-link"
            style={{ background: "none", border: 0, padding: 0, cursor: "pointer", fontSize: 13, color: "var(--ink-2)" }}
            onClick={() => setOriginal(!original)}
          >
            {original ? "Voir la traduction" : "Voir l'original"}
          </button>
        )}
      </div>
      <div style={{ marginTop: 8 }} lang={translated && !original ? "fr" : undefined}>
        <Prose text={shown} />
      </div>
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        {long ? (
          <button type="button" className="btn-secondary" onClick={() => setOpen(!open)} aria-expanded={open}>
            {open ? "Replier" : "Lire la suite"}
          </button>
        ) : (
          <span />
        )}
        {translated && !original && (
          <span style={{ color: "var(--ink-3)", fontSize: 12 }}>Traduction automatique</span>
        )}
      </div>
    </div>
  );
}

export function CultureLoading({ what }: { what: string }) {
  return (
    <div className="state glass" aria-busy="true">
      <span className="label">Recherche en cours</span>
      <p style={{ margin: 0 }}>
        {what} : Discogs, MusicBrainz et Wikipedia sont interrogés (une dizaine de secondes la première fois, instantané ensuite).
      </p>
      <div className="meter" style={{ width: 220 }}>
        <span className="skeleton" style={{ width: "100%" }} />
      </div>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ErrorState, GridSkeleton } from "@/components/States";
import { useApi } from "@/lib/api";
import type { Album, SearchHit } from "@/lib/types";

function Tile({ href, cover, title, subtitle, badge }: {
  href: string;
  cover: string | null;
  title: string;
  subtitle: string;
  badge?: string | null;
}) {
  return (
    <Link href={href} className="card card-link">
      {cover ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img className="cover" src={cover} alt="" loading="lazy" />
      ) : (
        <div className="cover" aria-hidden="true" />
      )}
      <div className="album-meta">
        <span className="album-title">{title}</span>
        <span className="album-artist">{subtitle}</span>
        {badge && (
          <span className="cluster" style={{ marginTop: 8 }}>
            <span className="pill">{badge}</span>
          </span>
        )}
      </div>
    </Link>
  );
}

/** Valeur stabilisée après une pause de frappe (évite une recherche Discogs par lettre). */
function useDebounced(value: string, delay: number) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}

export default function CulturePage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const albums = useApi<{ total: number; albums: Album[] }>("/library/albums?sort=added_at&limit=2000");
  const q = useDebounced(query.trim(), 600);
  const discogs = useApi<SearchHit[]>(q.length >= 3 ? `/culture/search?q=${encodeURIComponent(q)}` : null);

  const visible = useMemo(() => {
    const list = albums.data?.albums ?? [];
    const needle = query.trim().toLowerCase();
    const found = needle
      ? list.filter((a) => `${a.title_clean} ${a.artists.join(" ")} ${a.label ?? ""}`.toLowerCase().includes(needle))
      : list;
    return found.slice(0, needle ? 12 : 48);
  }, [albums.data, query]);

  const elsewhere = (discogs.data ?? []).filter((h) => !h.in_library);
  const searching = query.trim().length >= 3;

  function random() {
    const list = (albums.data?.albums ?? []).filter((a) => a.discogs?.found);
    const pick = list[Math.floor(Math.random() * list.length)];
    if (pick) router.push(`/culture/album/${pick.spotify_id}`);
  }

  return (
    <>
      <section className="page-head">
        <span className="label">Culture musicale</span>
        <h1 className="page-title" style={{ marginTop: 10 }}>
          Derrière les disques
        </h1>
        <p className="subtitle">
          Cherche n&apos;importe quel album, dans ta bibliothèque ou ailleurs : son histoire, son label, les gens qui
          l&apos;ont fait, et les fils à tirer vers d&apos;autres disques. Ce que tu possèdes déjà est signalé.
        </p>
        <div className="cluster" style={{ marginTop: 16 }}>
          <label className="sr-only" htmlFor="culture-search">
            Chercher un album, un artiste ou un label
          </label>
          <input
            id="culture-search"
            className="input"
            style={{ maxWidth: 420 }}
            placeholder="Album, artiste ou label"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="button" className="btn" onClick={random} disabled={!albums.data}>
            Un album au hasard
          </button>
        </div>
      </section>

      {albums.error ? (
        <ErrorState error={albums.error} onRetry={albums.reload} />
      ) : albums.loading ? (
        <GridSkeleton />
      ) : (
        <section>
          {searching && (
            <h2 style={{ marginBottom: 14 }}>
              Dans ta bibliothèque{visible.length ? "" : " : rien"}
            </h2>
          )}
          <div className="grid-albums">
            {visible.map((a) => (
              <Tile
                key={a.spotify_id}
                href={`/culture/album/${a.spotify_id}`}
                cover={a.cover_url}
                title={a.title_clean}
                subtitle={`${a.primary_artist}${a.release_year ? ` · ${a.release_year}` : ""}`}
              />
            ))}
          </div>
        </section>
      )}

      {searching && (
        <section style={{ marginTop: 32 }}>
          <h2 style={{ marginBottom: 6 }}>Partout ailleurs</h2>
          <p className="subtitle" style={{ marginBottom: 14 }}>
            Résultats Discogs, hors de ta bibliothèque.
          </p>
          {discogs.error ? (
            <ErrorState error={discogs.error} onRetry={discogs.reload} />
          ) : discogs.loading || q !== query.trim() ? (
            <GridSkeleton count={6} />
          ) : elsewhere.length === 0 ? (
            <p className="subtitle">Aucun autre album trouvé pour « {q} ».</p>
          ) : (
            <div className="grid-albums">
              {elsewhere.map((h) => (
                <Tile
                  key={h.fiche}
                  href={`/culture/album/${h.fiche}`}
                  cover={h.cover_url}
                  title={h.title}
                  subtitle={`${h.artist}${h.year ? ` · ${h.year}` : ""}`}
                  badge={h.styles[0] ?? null}
                />
              ))}
            </div>
          )}
        </section>
      )}
    </>
  );
}

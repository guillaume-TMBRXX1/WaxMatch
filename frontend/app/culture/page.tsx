"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { ErrorState, GridSkeleton } from "@/components/States";
import { useApi } from "@/lib/api";
import type { Album } from "@/lib/types";

export default function CulturePage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const albums = useApi<{ total: number; albums: Album[] }>("/library/albums?sort=added_at&limit=2000");

  const visible = useMemo(() => {
    const list = albums.data?.albums ?? [];
    const q = query.trim().toLowerCase();
    const found = q ? list.filter((a) => `${a.title_clean} ${a.artists.join(" ")} ${a.label ?? ""}`.toLowerCase().includes(q)) : list;
    return found.slice(0, 48);
  }, [albums.data, query]);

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
          Choisis un album de ta bibliothèque : son histoire, son label, les gens qui l&apos;ont fait, et les fils à
          tirer vers d&apos;autres disques. Ce que tu possèdes déjà est signalé, pour relier ce que tu écoutes.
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
        <div className="grid-albums">
          {visible.map((a) => (
            <Link key={a.spotify_id} href={`/culture/album/${a.spotify_id}`} className="card card-link">
              {a.cover_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img className="cover" src={a.cover_url} alt="" loading="lazy" />
              ) : (
                <div className="cover" aria-hidden="true" />
              )}
              <div className="album-meta">
                <span className="album-title">{a.title_clean}</span>
                <span className="album-artist">
                  {a.primary_artist}
                  {a.release_year ? ` · ${a.release_year}` : ""}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
      {albums.data && visible.length === 0 && (
        <p className="subtitle">Aucun album ne correspond à « {query} ».</p>
      )}
    </>
  );
}

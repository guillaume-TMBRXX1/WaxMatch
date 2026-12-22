"use client";

import Link from "next/link";
import { use } from "react";
import { Bio, CultureLoading, RefLink, RefList, spotifySearch, WikiBlock, WorkList } from "@/components/Culture";
import { LabelMusicBrainz } from "@/components/MusicBrainz";
import { ErrorState } from "@/components/States";
import { useApi } from "@/lib/api";
import type { LabelStory } from "@/lib/types";

export default function LabelCulturePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const story = useApi<LabelStory>(`/culture/labels/${id}`);
  if (story.error) return <ErrorState error={story.error} onRetry={story.reload} />;
  if (story.loading || !story.data) return <CultureLoading what="Fiche du label" />;
  const { card, library } = story.data;

  return (
    <>
      <section className="page-head">
        <Link href="/culture" className="label" style={{ textDecoration: "none" }}>
          ← Culture
        </Link>
        <div className="cluster" style={{ gap: 20, marginTop: 14, alignItems: "flex-start" }}>
          {card.image_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="cover-lg" src={card.image_url} alt="" style={{ objectFit: "contain" }} />
          )}
          <div style={{ flex: "1 1 280px", minWidth: 0 }}>
            <span className="label">Label</span>
            <h1 className="page-title" style={{ marginTop: 6 }}>
              {card.name}
            </h1>
            {card.parent && (
              <p className="subtitle" style={{ marginTop: 6 }}>
                Dépend de <RefLink item={card.parent} />
              </p>
            )}
            {card.discogs_url && (
              <a className="btn-secondary" href={card.discogs_url} target="_blank" rel="noopener noreferrer" style={{ marginTop: 12 }}>
                Discogs
              </a>
            )}
          </div>
        </div>
      </section>

      <div className="culture-grid">
        <div className="stack">
          <WikiBlock wiki={card.wiki} />
          <Bio text={card.profile} translated={card.profile_fr} title="Histoire du label (Discogs)" />
          <LabelMusicBrainz mb={card.mb} />
          {card.sublabels.length > 0 && (
            <div>
              <span className="label">Sous-labels</span>
              <div style={{ marginTop: 8 }}>
                <RefList items={card.sublabels} />
              </div>
            </div>
          )}
        </div>
        <div className="stack">
          {card.artists.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">Artistes phares</span>
              <p className="subtitle" style={{ margin: "6px 0 0" }}>
                Leurs disques chez ce label les plus recherchés sur Discogs.
              </p>
              <ul className="work-list">
                {card.artists.map((a) => (
                  <li key={a.name}>
                    {a.spotify_id ? (
                      <Link className="ref-link" href={`/culture/album/${a.spotify_id}`} style={{ fontWeight: 700 }}>
                        {a.name}
                      </Link>
                    ) : (
                      <a className="ref-link" href={spotifySearch(a.name)} target="_blank" rel="noopener noreferrer" style={{ fontWeight: 600 }}>
                        {a.name}
                      </a>
                    )}
                    <span style={{ color: "var(--ink-2)", fontSize: 13 }}>{a.titles.join(" · ")}</span>
                    {a.in_library > 0 && <span className="pill premium">♪ {a.in_library}</span>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          {library.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">De ces artistes, dans ta bibliothèque</span>
              <WorkList works={library} />
            </section>
          )}
        </div>
      </div>
    </>
  );
}

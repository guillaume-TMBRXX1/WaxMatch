"use client";

import Link from "next/link";
import { use } from "react";
import { Bio, CultureLoading, RefList, WikiBlock, WorkList } from "@/components/Culture";
import { ArtistMusicBrainz } from "@/components/MusicBrainz";
import { ErrorState } from "@/components/States";
import { useApi } from "@/lib/api";
import type { ArtistStory } from "@/lib/types";

export default function ArtistCulturePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const story = useApi<ArtistStory>(`/culture/artists/${id}`);
  if (story.error) return <ErrorState error={story.error} onRetry={story.reload} />;
  if (story.loading || !story.data) return <CultureLoading what="Fiche de l'artiste" />;
  const { card, albums, credits, library } = story.data;

  return (
    <>
      <section className="page-head">
        <Link href="/culture" className="label" style={{ textDecoration: "none" }}>
          ← Culture
        </Link>
        <div className="cluster" style={{ gap: 20, marginTop: 14, alignItems: "flex-start" }}>
          {card.image_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="cover-lg" src={card.image_url} alt="" />
          )}
          <div style={{ flex: "1 1 280px", minWidth: 0 }}>
            <h1 className="page-title">{card.name}</h1>
            {card.real_name && card.real_name !== card.name && (
              <p className="subtitle" style={{ marginTop: 6 }}>
                De son vrai nom {card.real_name}
              </p>
            )}
            <div className="cluster" style={{ marginTop: 12 }}>
              {library.length > 0 && <span className="pill premium">{library.length} album{library.length > 1 ? "s" : ""} dans ta bibliothèque</span>}
              {card.discogs_url && (
                <a className="btn-secondary" href={card.discogs_url} target="_blank" rel="noopener noreferrer">
                  Discogs
                </a>
              )}
            </div>
          </div>
        </div>
      </section>

      <div className="culture-grid">
        <div className="stack">
          <WikiBlock wiki={card.wiki} />
          <Bio text={card.profile} translated={card.profile_fr} />
          <ArtistMusicBrainz mb={card.mb} />
          {/* Sans MusicBrainz, les membres et groupes de Discogs (MusicBrainz les donne avec leurs périodes). */}
          {card.members.length > 0 && !card.mb?.members.length && (
            <div>
              <span className="label">Membres</span>
              <div style={{ marginTop: 8 }}>
                <RefList items={card.members} />
              </div>
            </div>
          )}
          {card.groups.length > 0 && !card.mb?.member_of.length && (
            <div>
              <span className="label">A joué dans</span>
              <div style={{ marginTop: 8 }}>
                <RefList items={card.groups} />
              </div>
            </div>
          )}
          {card.aliases.length > 0 && (
            <div>
              <span className="label">Autres noms</span>
              <div style={{ marginTop: 8 }}>
                <RefList items={card.aliases} />
              </div>
            </div>
          )}
          {credits.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">A travaillé pour d&apos;autres artistes</span>
              <p className="subtitle" style={{ margin: "6px 0 0" }}>
                Productions, écriture, sessions… Ce que tu as déjà est en tête de liste.
              </p>
              <WorkList works={credits} />
            </section>
          )}
        </div>
        <div className="stack">
          {library.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">Dans ta bibliothèque</span>
              <WorkList works={library} />
            </section>
          )}
          {albums.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">Discographie (Discogs)</span>
              <WorkList works={albums} />
            </section>
          )}
        </div>
      </div>
    </>
  );
}

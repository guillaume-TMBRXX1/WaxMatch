"use client";

import Link from "next/link";
import { Bio, WikiBlock } from "@/components/Culture";
import type { MbAlbum, MbArtist, MbLabel, MbLink, MbMember } from "@/lib/types";

/** Blocs MusicBrainz de l'onglet Culture : repères, sessions, musiciens, membres, liens. */

function Pills({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="cluster" style={{ gap: 6 }}>
      {items.map((f) => (
        <span key={f} className="pill">
          {f}
        </span>
      ))}
    </div>
  );
}

function Links({ links, url }: { links: MbLink[]; url: string }) {
  return (
    <div className="cluster" style={{ gap: 12, fontSize: 13 }}>
      {links.map((l) => (
        <a key={l.url} className="ref-link" href={l.url} target="_blank" rel="noopener noreferrer">
          {l.label}
        </a>
      ))}
      <a className="ref-link" href={url} target="_blank" rel="noopener noreferrer" style={{ color: "var(--ink-2)" }}>
        MusicBrainz
      </a>
    </div>
  );
}

function trackList(tracks: string[]) {
  if (tracks.length === 0) return "tout l'album";
  return `${tracks.length > 1 ? "pistes" : "piste"} ${tracks.join(", ")}`;
}

function formatRating(rating: number, votes: number) {
  return `${rating.toLocaleString("fr-FR", { maximumFractionDigits: 1 })}/5 (${votes} vote${votes > 1 ? "s" : ""})`;
}

export function AlbumMusicBrainz({ mb }: { mb: MbAlbum | null }) {
  if (!mb) return null;
  const facts = [
    mb.first_release && `Première sortie : ${mb.first_release}`,
    mb.kind,
    mb.rating != null && mb.votes > 0 && `Note : ${formatRating(mb.rating, mb.votes)}`,
    ...mb.genres,
  ].filter(Boolean) as string[];
  const notable = mb.tracks.filter((t) => t.writers.length > 0 || t.cover || t.samples.length > 0 || t.sampled_by.length > 0);

  return (
    <section className="stack" aria-labelledby="mb-album">
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        <h2 id="mb-album">Selon MusicBrainz</h2>
        <Links links={mb.links} url={mb.url} />
      </div>
      <Pills items={facts} />
      {mb.lists.length > 0 && (
        <p style={{ margin: 0, color: "var(--ink-2)" }}>
          Cité dans {mb.lists.length > 1 ? "les listes" : "la liste"} : {mb.lists.join(" · ")}
        </p>
      )}
      <div className="culture-grid">
        <div className="stack">
          <WikiBlock wiki={mb.wiki} />
          {mb.sessions.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">Sessions</span>
              {mb.recorded && (
                <p className="subtitle" style={{ margin: "6px 0 0" }}>
                  Enregistré : {mb.recorded}
                </p>
              )}
              <ul className="work-list">
                {mb.sessions.map((s) => (
                  <li key={`${s.step}-${s.place}`}>
                    <span style={{ color: "var(--ink-2)", minWidth: 110 }}>{s.step}</span>
                    <span style={{ fontWeight: 600 }}>
                      {s.place}
                      {s.area ? ` (${s.area})` : ""}
                    </span>
                    {s.dates && <span style={{ color: "var(--ink-2)", fontSize: 13 }}>{s.dates}</span>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <Bio text={mb.annotation} translated={mb.annotation_fr} title="Notes MusicBrainz" />
        </div>
        <div className="stack">
          {mb.players.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">Qui joue quoi</span>
              <ul className="work-list">
                {mb.players.map((p) => (
                  <li key={p.name}>
                    <span style={{ fontWeight: 600 }}>{p.name}</span>
                    <span style={{ color: "var(--ink-2)", fontSize: 13 }}>
                      {p.instruments.join(", ")} · {trackList(p.tracks)}
                    </span>
                    {p.in_library > 0 && <span className="pill premium">♪ {p.in_library}</span>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          {notable.length > 0 && (
            <section className="card" style={{ padding: 20 }}>
              <span className="label">Auteurs, reprises et samples</span>
              <ol className="work-list" style={{ marginTop: 12 }}>
                {notable.map((t) => (
                  <li key={t.position}>
                    <span style={{ color: "var(--ink-3)", minWidth: 28 }}>{t.position}</span>
                    <span style={{ fontWeight: 600 }}>{t.title}</span>
                    {t.cover && <span className="pill">Reprise</span>}
                    {t.writers.length > 0 && (
                      <span style={{ color: "var(--ink-2)", fontSize: 13, width: "100%", paddingLeft: 38 }}>
                        écrit par {t.writers.join(", ")}
                      </span>
                    )}
                    {t.samples.length > 0 && (
                      <span style={{ color: "var(--ink-2)", fontSize: 13, width: "100%", paddingLeft: 38 }}>
                        sample : {t.samples.join(" ; ")}
                      </span>
                    )}
                    {t.sampled_by.length > 0 && (
                      <span style={{ color: "var(--ink-2)", fontSize: 13, width: "100%", paddingLeft: 38 }}>
                        samplé par {t.sampled_by.join(" ; ")} (dans ta bibliothèque)
                      </span>
                    )}
                  </li>
                ))}
              </ol>
            </section>
          )}
        </div>
      </div>
    </section>
  );
}

function MemberList({ members }: { members: MbMember[] }) {
  return (
    <ul className="work-list" style={{ marginTop: 8 }}>
      {members.map((m) => (
        <li key={m.mbid || m.name}>
          {m.discogs_id ? (
            <Link className="ref-link" href={`/culture/artiste/${m.discogs_id}`} style={{ fontWeight: 600 }}>
              {m.name}
            </Link>
          ) : (
            <span style={{ fontWeight: 600 }}>{m.name}</span>
          )}
          {m.period && <span style={{ color: "var(--ink-2)", fontSize: 13 }}>{m.period}</span>}
          {m.instruments.length > 0 && (
            <span style={{ color: "var(--ink-2)", fontSize: 13 }}>{m.instruments.join(", ")}</span>
          )}
          {m.original && <span className="pill">Fondateur</span>}
          {m.in_library > 0 && <span className="pill premium">♪ {m.in_library}</span>}
        </li>
      ))}
    </ul>
  );
}

export function ArtistMusicBrainz({ mb }: { mb: MbArtist | null }) {
  if (!mb) return null;
  const facts = [mb.kind, ...mb.facts].filter(Boolean) as string[];
  const about = mb.disambiguation_fr ?? mb.disambiguation;
  return (
    <section className="panel stack" style={{ gap: 12 }} aria-label="Repères MusicBrainz">
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        <span className="label">Repères (MusicBrainz)</span>
        <Links links={mb.links} url={mb.url} />
      </div>
      {about && <p style={{ margin: 0, color: "var(--ink-2)" }}>{about}</p>}
      <Pills items={facts} />
      {mb.genres.length > 0 && <Pills items={mb.genres} />}
      {mb.members.length > 0 && (
        <div>
          <span className="label">Membres et périodes</span>
          <MemberList members={mb.members} />
        </div>
      )}
      {mb.member_of.length > 0 && (
        <div>
          <span className="label">Groupes et périodes</span>
          <MemberList members={mb.member_of} />
        </div>
      )}
      {mb.annotation && <Bio text={mb.annotation} translated={mb.annotation_fr} title="Notes MusicBrainz" />}
    </section>
  );
}

export function LabelMusicBrainz({ mb }: { mb: MbLabel | null }) {
  if (!mb) return null;
  return (
    <section className="panel stack" style={{ gap: 12 }} aria-label="Repères MusicBrainz">
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        <span className="label">Repères (MusicBrainz)</span>
        <Links links={mb.links} url={mb.url} />
      </div>
      <Pills items={mb.facts} />
      {mb.founders.length > 0 && (
        <p style={{ margin: 0 }}>
          Fondé par <strong>{mb.founders.join(", ")}</strong>
        </p>
      )}
      {mb.genres.length > 0 && <Pills items={mb.genres} />}
      {mb.annotation && <Bio text={mb.annotation} translated={mb.annotation_fr} title="Notes MusicBrainz" />}
    </section>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";
import { Bio, CultureLoading, Prose, RefLink, RefList, spotifySearch, WikiBlock, WorkList } from "@/components/Culture";
import { LoginLink } from "@/components/LoginLink";
import { AlbumMusicBrainz } from "@/components/MusicBrainz";
import { AlbumReception } from "@/components/Reception";
import { ErrorState } from "@/components/States";
import { api, ApiError, useApi } from "@/lib/api";
import type { AlbumStory, CultureStatus, SpotifyCandidate, StoryText } from "@/lib/types";

const KIND_LABEL: Record<string, string> = {
  label: "Label",
  person: "Collaborateur",
  members: "Groupe",
  groups: "Groupes",
  studio: "Studio",
  library: "Ta bibliothèque",
};

const TYPE_LABEL: Record<string, string> = { album: "Album", single: "Single / EP", compilation: "Compilation" };

/** Ajout à ta bibliothèque Spotify d'un album trouvé hors bibliothèque. */
function AddToLibrary({ story }: { story: AlbumStory }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [candidates, setCandidates] = useState<SpotifyCandidate[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reconnect, setReconnect] = useState(false);

  async function show() {
    setOpen(true);
    setError(null);
    setBusy("search");
    try {
      setCandidates(await api<SpotifyCandidate[]>(`/culture/albums/${story.spotify_id}/spotify`));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  async function save(c: SpotifyCandidate) {
    setBusy(c.spotify_id);
    setError(null);
    try {
      const r = await api<{ spotify_id: string }>(`/culture/spotify/${c.spotify_id}/save`, { method: "POST" });
      router.replace(`/culture/album/${r.spotify_id}`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) setReconnect(true);
      setError(e instanceof ApiError ? e.message.replace(/^reconnexion : /, "") : String(e));
      setBusy(null);
    }
  }

  return (
    <section className="panel">
      <div className="cluster" style={{ justifyContent: "space-between", gap: 12 }}>
        <div style={{ flex: "1 1 260px" }}>
          <span className="label">Hors de ta bibliothèque</span>
          <p style={{ margin: "6px 0 0", color: "var(--ink-2)" }}>
            Ajoute cet album à tes albums Spotify : il rejoindra WaxMatch (offres vinyles, liens Culture).
          </p>
        </div>
        {!open && (
          <button type="button" className="btn" onClick={show}>
            Ajouter à ma bibliothèque
          </button>
        )}
      </div>
      {open && busy === "search" && <p style={{ marginBottom: 0 }}>Recherche sur Spotify…</p>}
      {candidates && candidates.length === 0 && (
        <p style={{ marginBottom: 0 }}>
          Introuvable sur Spotify.{" "}
          <a className="ref-link" href={spotifySearch(`${story.artist} ${story.title}`)} target="_blank" rel="noopener noreferrer">
            Chercher dans Spotify
          </a>
        </p>
      )}
      {candidates && candidates.length > 0 && (
        <ul className="work-list" style={{ marginTop: 14, gap: 10 }}>
          {candidates.map((c) => (
            <li key={c.spotify_id} style={{ alignItems: "center" }}>
              {c.cover_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={c.cover_url} alt="" width={48} height={48} style={{ borderRadius: 6, flex: "none" }} />
              ) : (
                <span className="skeleton" style={{ width: 48, height: 48, borderRadius: 6, flex: "none" }} />
              )}
              <span style={{ flex: "1 1 150px", minWidth: 0 }}>
                <span style={{ fontWeight: 700, display: "block" }}>{c.title}</span>
                <span style={{ color: "var(--ink-2)", fontSize: 13 }}>
                  {c.artist}
                  {c.year ? ` · ${c.year}` : ""}
                  {c.album_type ? ` · ${TYPE_LABEL[c.album_type] ?? c.album_type}` : ""}
                  {c.total_tracks ? ` · ${c.total_tracks} titres` : ""}
                </span>
              </span>
              {c.in_library ? (
                <span className="pill premium">Déjà ajouté</span>
              ) : (
                <button type="button" className="btn-secondary" disabled={busy !== null} onClick={() => save(c)}>
                  {busy === c.spotify_id ? "Ajout…" : "Ajouter"}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p className="negative" role="alert" style={{ marginBottom: 0 }}>
          {error}{" "}
          {reconnect && (
            <LoginLink className="ref-link">Se reconnecter à Spotify</LoginLink>
          )}
        </p>
      )}
    </section>
  );
}

function WrittenText({ story, status }: { story: AlbumStory; status: CultureStatus | null }) {
  const [text, setText] = useState<StoryText | null>(story.text);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setText(story.text), [story]);

  async function write(refresh = false) {
    setBusy(true);
    setError(null);
    try {
      setText(await api<StoryText>(`/culture/albums/${story.spotify_id}/text${refresh ? "?refresh=true" : ""}`, { method: "POST" }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (text) {
    return (
      <section className="card" style={{ padding: 24 }}>
        <span className="label">La chronique</span>
        <div style={{ marginTop: 12 }}>
          <Prose text={text.text} />
        </div>
        <div className="cluster" style={{ justifyContent: "space-between", marginTop: 8 }}>
          <span style={{ color: "var(--ink-3)", fontSize: 12 }}>
            Rédigée par Claude à partir des seules données Discogs et Wikipedia ci-dessous.
          </span>
          <button type="button" className="btn-secondary" disabled={busy} onClick={() => write(true)}>
            {busy ? "Rédaction…" : "Réécrire"}
          </button>
        </div>
        {error && <p className="negative" role="alert">{error}</p>}
      </section>
    );
  }
  if (!status?.writer || !story.found) return null;
  return (
    <section className="panel cluster" style={{ justifyContent: "space-between", gap: 12 }}>
      <div style={{ flex: "1 1 280px" }}>
        <span className="label">La chronique</span>
        <p style={{ margin: "6px 0 0", color: "var(--ink-2)" }}>
          Un texte à lire, façon AllMusic, rédigé par Claude à partir des faits de cette fiche. Quelques centimes, une
          seule fois par album.
        </p>
      </div>
      <button type="button" className="btn" disabled={busy} onClick={() => write()}>
        {busy ? "Rédaction (≈ 20 s)…" : "Rédiger la chronique"}
      </button>
      {error && <p className="negative" role="alert" style={{ width: "100%", margin: 0 }}>{error}</p>}
    </section>
  );
}

export default function AlbumCulturePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [refresh, setRefresh] = useState(0);
  const story = useApi<AlbumStory>(`/culture/albums/${id}${refresh ? `?refresh=true&r=${refresh}` : ""}`);
  const status = useApi<CultureStatus>("/culture/status");
  const s = story.data;

  if (story.error) return <ErrorState error={story.error} onRetry={story.reload} />;
  if (story.loading || !s) return <CultureLoading what="Histoire de l'album" />;

  const card = s.artist_card;
  const facts = [
    s.year && `${s.year}`,
    s.label && `${s.label.name}${s.catno ? ` · ${s.catno}` : ""}`,
    s.country,
    ...s.studios.map((st) => `Enregistré à ${st}`),
  ].filter(Boolean) as string[];

  return (
    <>
      <section className="page-head">
        <Link href="/culture" className="label" style={{ textDecoration: "none" }}>
          ← Culture
        </Link>
        <div className="cluster" style={{ gap: 20, marginTop: 14, alignItems: "flex-start" }}>
          {s.cover_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="cover-lg" src={s.cover_url} alt="" />
          ) : (
            <div className="cover-lg" aria-hidden="true" />
          )}
          <div style={{ flex: "1 1 280px", minWidth: 0 }}>
            <h1 className="page-title">{s.title}</h1>
            <p className="subtitle" style={{ marginTop: 6, fontSize: 18 }}>
              {card ? <RefLink item={{ kind: "artist", id: card.id, name: s.artist, active: null, in_library: 0 }} /> : s.artist}
            </p>
            <div className="cluster" style={{ marginTop: 10 }}>
              {!s.in_library && <span className="pill premium">Hors de ta bibliothèque</span>}
              {facts.map((f) => (
                <span key={f} className="pill">
                  {f}
                </span>
              ))}
              {[...s.genres, ...s.styles].slice(0, 6).map((g) => (
                <span key={g} className="pill">
                  {g}
                </span>
              ))}
            </div>
            <div className="cluster" style={{ marginTop: 14 }}>
              {s.in_library && (
                <Link className="btn-secondary" href={`/album/${s.spotify_id}`}>
                  Offres vinyles
                </Link>
              )}
              <a
                className="btn-secondary"
                href={s.spotify_url ?? spotifySearch(`${s.artist} ${s.title}`)}
                target="_blank"
                rel="noopener noreferrer"
              >
                Écouter
              </a>
              {s.discogs_url && (
                <a className="btn-secondary" href={s.discogs_url} target="_blank" rel="noopener noreferrer">
                  Discogs
                </a>
              )}
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setRefresh(Date.now())}
                title="Redemande les données à Discogs, MusicBrainz et Wikipedia (sinon gardées 30 jours)"
              >
                Actualiser
              </button>
            </div>
          </div>
        </div>
      </section>

      {!s.found && (
        <div className="state glass" style={{ marginBottom: 24 }}>
          <h2>Album introuvable sur Discogs</h2>
          <p className="subtitle" style={{ margin: 0 }}>
            Sans fiche Discogs, pas de crédits ni de label détaillé. Seuls les liens avec ta bibliothèque sont affichés.
          </p>
        </div>
      )}

      <div className="stack" style={{ gap: 24 }}>
        {!s.in_library && <AddToLibrary story={s} />}
        <WrittenText story={s} status={status.data} />

        {s.connections.length > 0 && (
          <section>
            <h2 style={{ marginBottom: 14 }}>Les fils à tirer</h2>
            <div className="stack">
              {s.connections.map((c, i) => (
                <article key={i} className="panel thread" data-kind={c.kind}>
                  <div className="cluster" style={{ justifyContent: "space-between" }}>
                    <span className="label">
                      {KIND_LABEL[c.kind]} · {c.title}
                    </span>
                    {c.ref?.id && (
                      <Link className="ref-link" href={c.ref.kind === "label" ? `/culture/label/${c.ref.id}` : `/culture/artiste/${c.ref.id}`} style={{ fontSize: 13 }}>
                        Ouvrir la fiche →
                      </Link>
                    )}
                  </div>
                  <p style={{ margin: "8px 0 0", lineHeight: 1.6, maxWidth: "72ch" }}>{c.sentence}</p>
                  <WorkList works={c.works} />
                </article>
              ))}
            </div>
          </section>
        )}

        {s.discoveries.length > 0 && (
          <section className="card" style={{ padding: 20 }}>
            <span className="label">À découvrir</span>
            <p className="subtitle" style={{ margin: "6px 0 0" }}>
              Des disques reliés à cet album, d&apos;artistes absents de ta bibliothèque.
            </p>
            <WorkList works={s.discoveries} />
          </section>
        )}

        <AlbumReception reception={s.reception} />

        <AlbumMusicBrainz mb={s.mb} />

        <div className="culture-grid">
          <div className="stack">
            {card && (
              <section className="stack">
                <h2>{card.name}</h2>
                {card.real_name && card.real_name !== card.name && (
                  <span style={{ color: "var(--ink-2)" }}>De son vrai nom {card.real_name}</span>
                )}
                <WikiBlock wiki={card.wiki} />
                <Bio text={card.profile} translated={card.profile_fr} />
                {card.members.length > 0 && (
                  <div>
                    <span className="label">Membres</span>
                    <div style={{ marginTop: 8 }}>
                      <RefList items={card.members} />
                    </div>
                  </div>
                )}
                {card.groups.length > 0 && (
                  <div>
                    <span className="label">A joué dans</span>
                    <div style={{ marginTop: 8 }}>
                      <RefList items={card.groups} />
                    </div>
                  </div>
                )}
              </section>
            )}
            {s.label && (
              <section className="stack">
                <h2>
                  <RefLink item={{ kind: "label", id: s.label.id, name: s.label.name, active: null, in_library: 0 }} />
                </h2>
                <WikiBlock wiki={s.label.wiki} />
                <Bio text={s.label.profile} translated={s.label.profile_fr} title="Histoire du label (Discogs)" />
              </section>
            )}
            {s.notes && <Bio text={s.notes} translated={s.notes_fr} title="Notes de pochette (Discogs)" />}
          </div>

          <div className="stack">
            {s.credits.length > 0 && (
              <section className="card" style={{ padding: 20 }}>
                <span className="label">Crédits</span>
                <div className="stack" style={{ gap: 14, marginTop: 12 }}>
                  {s.credits.map((g) => (
                    <div key={g.category}>
                      <div style={{ fontWeight: 700, marginBottom: 6 }}>{g.label}</div>
                      <ul className="work-list" style={{ marginTop: 0 }}>
                        {g.people.map((p) => (
                          <li key={`${p.id ?? p.name}`}>
                            <RefLink item={{ kind: "artist", id: p.id, name: p.name, active: null, in_library: 0 }} />
                            <span style={{ color: "var(--ink-2)", fontSize: 13 }}>
                              {p.roles.join(", ")}
                              {p.tracks ? ` (${p.tracks})` : ""}
                            </span>
                            {p.in_library > 0 && <span className="pill premium">♪ {p.in_library}</span>}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </section>
            )}
            {s.tracks.length > 0 && (
              <section className="card" style={{ padding: 20 }}>
                <span className="label">Pistes</span>
                <ol className="work-list" style={{ marginTop: 12 }}>
                  {s.tracks.map((t, i) => (
                    <li key={i}>
                      <span style={{ color: "var(--ink-3)", minWidth: 28 }}>{t.position}</span>
                      <span style={{ fontWeight: 600 }}>{t.title}</span>
                      {t.duration && <span style={{ color: "var(--ink-3)" }}>{t.duration}</span>}
                      {t.writers.length > 0 && (
                        <span style={{ color: "var(--ink-2)", fontSize: 13, width: "100%", paddingLeft: 38 }}>
                          écrit par {t.writers.join(", ")}
                        </span>
                      )}
                    </li>
                  ))}
                </ol>
              </section>
            )}
          </div>
        </div>
      </div>
    </>
  );
}

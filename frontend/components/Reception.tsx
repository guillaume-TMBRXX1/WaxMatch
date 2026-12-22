"use client";

import { useState } from "react";
import { Bio } from "@/components/Culture";
import type { Reception, Review } from "@/lib/types";

/** Accueil critique d'un album, d'après Wikipedia : notes des médias, critiques mises en avant, synthèse. */

function Stars({ value }: { value: number }) {
  const full = Math.round(value * 5);
  return (
    <span aria-hidden="true" style={{ color: "var(--accent-2)", letterSpacing: 1 }}>
      {"★".repeat(full)}
      <span style={{ color: "var(--ink-3)" }}>{"★".repeat(5 - full)}</span>
    </span>
  );
}

function Highlight({ review }: { review: Review }) {
  const [original, setOriginal] = useState(false);
  const text = review.excerpt_fr && !original ? review.excerpt_fr : review.excerpt;
  const byline = [review.author, review.publication].filter(Boolean).join(", ");
  return (
    <figure className="card" style={{ padding: 20, margin: 0 }}>
      <blockquote
        lang={review.excerpt_fr && !original ? "fr" : "en"}
        style={{ margin: 0, paddingLeft: 14, borderLeft: "3px solid var(--accent-2)", lineHeight: 1.55 }}
      >
        {text}
      </blockquote>
      <figcaption className="cluster" style={{ marginTop: 12, gap: 10, fontSize: 13, color: "var(--ink-2)" }}>
        <span style={{ fontWeight: 600, color: "var(--ink)" }}>
          {byline}
          {review.date ? ` (${review.date})` : ""}
        </span>
        {review.score && <span className="pill">{review.score}</span>}
        {review.url && (
          <a className="ref-link" href={review.url} target="_blank" rel="noopener noreferrer">
            Lire la critique complète
          </a>
        )}
        {review.excerpt_fr && (
          <button
            type="button"
            className="ref-link"
            style={{ background: "none", border: 0, padding: 0, cursor: "pointer", fontSize: 13, color: "var(--ink-2)" }}
            onClick={() => setOriginal(!original)}
          >
            {original ? "Voir la traduction" : "Voir l'original"}
          </button>
        )}
      </figcaption>
    </figure>
  );
}

export function AlbumReception({ reception }: { reception: Reception | null }) {
  if (!reception) return null;
  const r = reception;
  return (
    <section className="stack" aria-labelledby="reception">
      <div className="cluster" style={{ justifyContent: "space-between" }}>
        <h2 id="reception">Accueil critique</h2>
        {r.aggregate && <span className="pill premium">{r.aggregate}</span>}
      </div>

      {r.highlights.length > 0 && (
        <div className="culture-grid">
          {r.highlights.map((h) => (
            <Highlight key={h.publication} review={h} />
          ))}
        </div>
      )}

      <div className="culture-grid">
        {r.ratings.length > 0 && (
          <section className="card" style={{ padding: 20 }}>
            <span className="label">Notes de la presse</span>
            <ul className="work-list">
              {r.ratings.map((rating) => (
                <li key={rating.publication} style={{ justifyContent: "space-between" }}>
                  {rating.url ? (
                    <a className="ref-link" href={rating.url} target="_blank" rel="noopener noreferrer" style={{ fontWeight: 600 }}>
                      {rating.publication}
                    </a>
                  ) : (
                    <span style={{ fontWeight: 600 }}>{rating.publication}</span>
                  )}
                  <span className="cluster" style={{ gap: 8, fontSize: 13, color: "var(--ink-2)", flexWrap: "nowrap", whiteSpace: "nowrap", marginLeft: "auto" }}>
                    {rating.value != null && <Stars value={rating.value} />}
                    <span style={{ minWidth: 44, textAlign: "right" }}>{rating.score}</span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
        <Bio text={r.summary} translated={r.summary_fr} title="Ce qu'en a dit la critique" />
      </div>

      {r.sources.length > 0 && (
        <p style={{ margin: 0, fontSize: 13, color: "var(--ink-3)" }}>
          D&apos;après{" "}
          {r.sources.map((s, i) => (
            <span key={s.url}>
              {i > 0 && " et "}
              <a className="ref-link" href={s.url} target="_blank" rel="noopener noreferrer">
                {s.label}
              </a>
            </span>
          ))}{" "}
          (licence CC BY-SA). Extraits traduits automatiquement ; les critiques complètes restent sur le site de chaque média.
        </p>
      )}
    </section>
  );
}

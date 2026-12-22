"""Texte de type « chronique » rédigé par Claude, uniquement à partir des faits collectés (Discogs, Wikipedia).

Optionnel : sans clé ANTHROPIC_API_KEY, la fiche reste complète (faits, crédits, liens), sans texte rédigé.
Le texte est rédigé à la demande, puis gardé : il n'est payé qu'une fois par album.
"""

import json

import anthropic

from app.culture.models import AlbumStory, StoryText

SYSTEM = """Tu es un rédacteur musical francophone, dans l'esprit des chroniques d'AllMusic. \
Tu écris pour un passionné de vinyles qui veut enrichir sa culture musicale et avoir envie de creuser.

Règles impératives :
- Appuie-toi UNIQUEMENT sur les faits fournis dans le JSON. N'invente aucun nom, aucune date, aucun chiffre, \
aucune anecdote. Si une information manque, n'en parle pas.
- Tu peux relier et mettre en perspective les faits fournis (un même label, un même producteur, des membres \
communs), sans ajouter de faits extérieurs.
- Quand un disque ou un artiste cité est marqué « dans_ta_bibliotheque », signale-le (« que tu as déjà »).
- Français soigné et vivant, phrases courtes, pas de superlatifs creux ni de formules publicitaires.

Format : 3 sections, chacune introduite par une ligne « ## Titre » :
## L'album (contexte, sortie, label, style)
## Les gens derrière (artiste ou membres, production, écriture, musiciens notables)
## Les fils à tirer (2 à 4 pistes d'écoute concrètes tirées des liens fournis, en expliquant le lien)
Entre 250 et 400 mots au total. Pas d'autre mise en forme que ces titres et des paragraphes."""


def story_facts(story: AlbumStory) -> dict:
    """Faits utiles au rédacteur, résumés pour limiter la taille (et donc le coût) de la requête."""
    card, label = story.artist_card, story.label
    return {
        "album": story.title,
        "artiste": story.artist,
        "annee": story.year,
        "sortie": story.released,
        "pays": story.country,
        "genres": story.genres,
        "styles": story.styles,
        "notes_pochette": story.notes[:800] or None,
        "studios": story.studios,
        "artiste_fiche": card and {
            "nom": card.name,
            "vrai_nom": card.real_name,
            "biographie_discogs": card.profile[:1800] or None,
            "wikipedia": card.wiki and card.wiki.extract[:1500],
            "membres": [{"nom": m.name, "actif": m.active, "dans_ta_bibliotheque": bool(m.in_library)}
                        for m in card.members[:12]],
            "autres_groupes": [g.name for g in card.groups[:8]],
        },
        "label": label and {
            "nom": label.name,
            "histoire_discogs": label.profile[:1200] or None,
            "wikipedia": label.wiki and label.wiki.extract[:1000],
            "label_parent": label.parent.name if label.parent else None,
            "artistes_phares": [{"nom": a.name, "disques": a.titles[:2], "dans_ta_bibliotheque": bool(a.in_library)}
                                for a in label.artists[:10]],
        },
        "credits": {g.label: [{"nom": p.name, "roles": p.roles[:3]} for p in g.people[:10]]
                    for g in story.credits if g.category != "autres"},
        "musicbrainz": story.mb and {
            "premiere_sortie": story.mb.first_release,
            "type": story.mb.kind,
            "periode_enregistrement": story.mb.recorded,
            "sessions": [f"{s.step} : {s.place}{f' ({s.area})' if s.area else ''}{f', {s.dates}' if s.dates else ''}"
                         for s in story.mb.sessions],
            "musiciens": [{"nom": p.name, "joue": p.instruments[:4], "pistes": p.tracks[:6] or "tout l'album"}
                          for p in story.mb.players[:15]],
            "reprises": [t.title for t in story.mb.tracks if t.cover],
            "samples": {t.title: t.samples[:3] for t in story.mb.tracks if t.samples},
            "listes_de_reference": story.mb.lists[:5],
            "wikipedia_album": story.mb.wiki and story.mb.wiki.extract[:1500],
        },
        "accueil_critique": story.reception and {
            "notes": [f"{r.publication} : {r.score}" for r in story.reception.ratings],
            "agregateur": story.reception.aggregate,
            "critiques": [{"media": r.publication, "auteur": r.author, "annee": r.date,
                           "extrait": r.excerpt_fr or r.excerpt} for r in story.reception.highlights],
            "synthese": (story.reception.summary_fr or story.reception.summary)[:1500],
        },
        "liens": [
            {"type": c.kind, "phrase": c.sentence,
             "disques": [{"artiste": w.artist, "titre": w.title, "annee": w.year, "role": w.role,
                          "dans_ta_bibliotheque": w.in_library} for w in c.works[:6]]}
            for c in story.connections
        ],
    }


class WriterError(Exception):
    pass


async def write_story(client: anthropic.AsyncAnthropic, model: str, story: AlbumStory) -> StoryText:
    facts = json.dumps(story_facts(story), ensure_ascii=False, separators=(",", ":"))
    try:
        response = await client.beta.messages.create(
            model=model,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": "low"},  # rédaction simple : peu de réflexion, coût réduit
            # Si la requête est refusée par un filtre de sécurité, l'API la relance sur un modèle de repli.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": f"Faits sur l'album (JSON) :\n{facts}\n\nRédige la chronique."}],
        )
    except anthropic.AuthenticationError as exc:
        raise WriterError("Clé ANTHROPIC_API_KEY refusée : vérifie le secret dans Colab") from exc
    except anthropic.PermissionDeniedError as exc:
        raise WriterError("Clé Anthropic sans accès à ce modèle (ou crédit épuisé)") from exc
    except anthropic.RateLimitError as exc:
        raise WriterError("Trop de demandes à Claude : réessaie dans une minute") from exc
    except anthropic.APIStatusError as exc:
        raise WriterError(f"Claude indisponible ({exc.status_code}) : {exc.message}"[:200]) from exc
    except anthropic.APIConnectionError as exc:
        raise WriterError("Impossible de joindre l'API Claude") from exc
    if response.stop_reason == "refusal":
        raise WriterError("Claude a refusé de rédiger ce texte")
    text = "\n".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise WriterError("Réponse vide de Claude")
    return StoryText(text=text, model=response.model)

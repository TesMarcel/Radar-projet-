import type { Opportunite, Signal, Verification } from "./types";

export class ErreurDonnees extends Error {}

const estTexte = (v: unknown): v is string => typeof v === "string" && v.length > 0;

/** Vérifie le fichier reçu : on ne fait pas aveuglément confiance à un JSON. */
export function lireDonnees(brut: unknown): Opportunite[] {
  if (typeof brut !== "object" || brut === null) throw new ErreurDonnees("format inattendu");
  const contenu = brut as { version?: unknown; opportunites?: unknown };
  if (contenu.version !== 1) throw new ErreurDonnees("version de données non prise en charge");
  if (!Array.isArray(contenu.opportunites)) throw new ErreurDonnees("liste d'opportunités absente");

  return contenu.opportunites.filter(estValide).map(completer);
}

// Champs facultatifs : un fichier plus ancien peut ne pas les contenir.
// « absent » devient null, pour que le reste du site n'ait qu'un seul cas à gérer.
const FACULTATIFS = [
  "url_officielle",
  "organisateur",
  "description",
  "date_debut",
  "date_fin",
  "date_limite_inscription",
  "recompenses",
  "frais_participation",
  "eligibilite",
  "doublon_de",
] as const;

function completer(o: Opportunite): Opportunite {
  const copie: Opportunite = {
    ...o,
    type: o.type ?? "autre",
    format: o.format ?? "inconnu",
    statut: o.statut ?? "a_verifier",
    dates_approximatives: o.dates_approximatives === true,
    themes: Array.isArray(o.themes) ? o.themes.filter((t): t is string => typeof t === "string").slice(0, 15) : [],
    verification: estVerification(o.verification) ? o.verification : null,
    derniere_mise_a_jour: o.derniere_mise_a_jour ?? o.premiere_detection,
    lieu: { pays: o.lieu.pays ?? null, ville: o.lieu.ville ?? null, texte: o.lieu.texte ?? null },
  };
  for (const champ of FACULTATIFS) copie[champ] = o[champ] ?? null;
  return copie;
}

function estVerification(v: unknown): v is Verification {
  if (typeof v !== "object" || v === null) return false;
  const x = v as Record<string, unknown>;
  return (
    typeof x.score === "number" &&
    x.score >= 0 &&
    x.score <= 100 &&
    Array.isArray(x.signaux) &&
    x.signaux.every((s) => typeof s === "object" && s !== null && typeof (s as Signal).message === "string") &&
    Array.isArray(x.sources_consultees) &&
    typeof x.conclusion === "string" &&
    typeof x.date === "string"
  );
}

function estValide(o: unknown): o is Opportunite {
  if (typeof o !== "object" || o === null) return false;
  const x = o as Record<string, unknown>;
  return (
    estTexte(x.source) &&
    estTexte(x.id_source) &&
    estTexte(x.titre) &&
    estTexte(x.url) &&
    estTexte(x.premiere_detection) &&
    typeof x.lieu === "object" &&
    x.lieu !== null
  );
}

export async function chargerDonnees(signal?: AbortSignal): Promise<Opportunite[]> {
  // `cache: "no-cache"` : toujours vérifier s'il existe une version plus récente.
  const reponse = await fetch("./data/opportunites.json", { cache: "no-cache", signal });
  if (!reponse.ok) throw new ErreurDonnees(`impossible de charger les données (HTTP ${reponse.status})`);
  return lireDonnees(await reponse.json());
}

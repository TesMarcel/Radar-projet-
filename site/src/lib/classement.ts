// Classement personnalisé (cahier des charges, section 10).
// Chaque critère donne une note de 0 à 1 ; le classement est leur moyenne
// pondérée par TES priorités. Chaque rang est expliqué.

import { compatibilite, type Compatibilite } from "./compatibilite";
import { prochaineEcheance } from "./filtres";
import type { Priorites, Profil } from "./profil";
import { cle, type Opportunite } from "./types";

export type Critere = keyof Priorites;

export const LIBELLES_CRITERE: Record<Critere, string> = {
  confiance: "Fiabilité (score anti-fraude)",
  competences: "Correspondance avec tes compétences",
  domaines: "Domaines que tu préfères",
  accessibilite: "Accessibilité (lieu, conditions)",
  recompenses: "Récompenses en argent",
  urgence: "Échéance proche (ne pas la rater)",
};

export interface Classement {
  opportunite: Opportunite;
  compat: Compatibilite;
  note: number; // 0 à 100
  notes: Record<Critere, number>; // 0 à 1 par critère
  raisons: string[]; // les critères qui ont le plus compté
}

const JOUR = 86_400_000;

function urgence(o: Opportunite, maintenant: Date): number {
  const e = prochaineEcheance(o, maintenant);
  if (!e) return 0;
  const jours = (new Date(e.iso).getTime() - maintenant.getTime()) / JOUR;
  if (jours < 2) return 0.4; // trop tard pour bien se préparer
  if (jours <= 14) return 1;
  if (jours <= 45) return 0.6;
  return 0.3;
}

const aDesRecompenses = (o: Opportunite): number =>
  !o.recompenses ? 0 : /pas de prix|points zindi|non monétaire/i.test(o.recompenses) && !/espèces|\$|€|usd|eur/i.test(o.recompenses) ? 0.3 : 1;

export function noter(profil: Profil, o: Opportunite, maintenant: Date): Classement {
  const compat = compatibilite(profil, o);
  const notes: Record<Critere, number> = {
    confiance: (o.verification?.score ?? 50) / 100,
    competences: compat.correspondantes.length + compat.manquantes.length
      ? compat.correspondantes.length / (compat.correspondantes.length + compat.manquantes.length)
      : 0.5,
    domaines: profil.domaines.includes(o.type) ? 1 : profil.domaines.length ? 0 : 0.5,
    accessibilite: compat.accessible ? (compat.difficultes.length ? 0.6 : 1) : 0,
    recompenses: aDesRecompenses(o),
    urgence: urgence(o, maintenant),
  };
  const p = profil.priorites;
  const total = (Object.keys(notes) as Critere[]).reduce((s, c) => s + p[c], 0);
  let note = total
    ? (100 * (Object.keys(notes) as Critere[]).reduce((s, c) => s + p[c] * notes[c], 0)) / total
    : 0;
  if (!compat.accessible) note = Math.min(note, 25); // non éligible : jamais en tête
  if (o.statut === "suspect") note = Math.min(note, 10);

  const raisons = (Object.keys(notes) as Critere[])
    .filter((c) => p[c] > 0 && notes[c] >= 0.75)
    .sort((a, b) => p[b] * notes[b] - p[a] * notes[a])
    .slice(0, 3)
    .map((c) => LIBELLES_CRITERE[c]);

  return { opportunite: o, compat, note: Math.round(note), notes, raisons };
}

export function classer(profil: Profil, liste: Opportunite[], maintenant: Date): Classement[] {
  return liste
    .map((o) => noter(profil, o, maintenant))
    .sort((a, b) => b.note - a.note || cle(a.opportunite).localeCompare(cle(b.opportunite)));
}

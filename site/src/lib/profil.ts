// Profil technique de l'utilisateur (cahier des charges, section 7).
// Gardé UNIQUEMENT dans ce navigateur (localStorage) : jamais envoyé en ligne,
// jamais dans le dépôt public.

import type { TypeOpportunite } from "./types";

export type Niveau = "debutant" | "intermediaire" | "avance";
export type Deplacement = "en_ligne" | "pays" | "partout";
export type StatutEtudiant = "etudiant" | "lyceen" | "autre";

/** Poids de chaque critère du classement (0 = ignoré, 3 = très important). */
export interface Priorites {
  confiance: number;
  competences: number;
  domaines: number;
  accessibilite: number;
  recompenses: number;
  urgence: number;
}

export interface Profil {
  competences: string[]; // langages, frameworks, outils… (« Python », « React », « Linux »)
  domaines: TypeOpportunite[];
  niveau: Niveau;
  statut: StatutEtudiant;
  deplacement: Deplacement;
  pays: string[]; // pays où je peux me rendre en présentiel
  priorites: Priorites;
}

export const PRIORITES_PAR_DEFAUT: Priorites = {
  confiance: 2,
  competences: 3,
  domaines: 2,
  accessibilite: 3,
  recompenses: 1,
  urgence: 1,
};

export const PROFIL_VIDE: Profil = {
  competences: [],
  domaines: [],
  niveau: "intermediaire",
  statut: "etudiant",
  deplacement: "en_ligne",
  pays: ["Cameroun"],
  priorites: PRIORITES_PAR_DEFAUT,
};

export const profilRempli = (p: Profil): boolean => p.competences.length > 0 || p.domaines.length > 0;

const CLE_STOCKAGE = "hackathon-radar:profil";

const textes = (v: unknown, max = 50): string[] =>
  Array.isArray(v)
    ? [...new Set(v.filter((x): x is string => typeof x === "string").map((x) => x.trim()).filter(Boolean))].slice(0, max)
    : [];

const choix = <T extends string>(v: unknown, permis: readonly T[], defaut: T): T =>
  permis.includes(v as T) ? (v as T) : defaut;

const poids = (v: unknown, defaut: number): number =>
  typeof v === "number" && Number.isInteger(v) && v >= 0 && v <= 3 ? v : defaut;

/** Relit un profil stocké en vérifiant chaque champ : un stockage abîmé ne casse rien. */
export function normaliserProfil(brut: unknown): Profil {
  if (typeof brut !== "object" || brut === null) return PROFIL_VIDE;
  const x = brut as Record<string, unknown>;
  const p = (typeof x.priorites === "object" && x.priorites !== null ? x.priorites : {}) as Record<string, unknown>;
  return {
    competences: textes(x.competences),
    domaines: textes(x.domaines, 10) as TypeOpportunite[],
    niveau: choix(x.niveau, ["debutant", "intermediaire", "avance"] as const, PROFIL_VIDE.niveau),
    statut: choix(x.statut, ["etudiant", "lyceen", "autre"] as const, PROFIL_VIDE.statut),
    deplacement: choix(x.deplacement, ["en_ligne", "pays", "partout"] as const, PROFIL_VIDE.deplacement),
    pays: textes(x.pays, 30),
    priorites: {
      confiance: poids(p.confiance, PRIORITES_PAR_DEFAUT.confiance),
      competences: poids(p.competences, PRIORITES_PAR_DEFAUT.competences),
      domaines: poids(p.domaines, PRIORITES_PAR_DEFAUT.domaines),
      accessibilite: poids(p.accessibilite, PRIORITES_PAR_DEFAUT.accessibilite),
      recompenses: poids(p.recompenses, PRIORITES_PAR_DEFAUT.recompenses),
      urgence: poids(p.urgence, PRIORITES_PAR_DEFAUT.urgence),
    },
  };
}

export function lireProfil(stockage: Pick<Storage, "getItem"> = localStorage): Profil {
  try {
    return normaliserProfil(JSON.parse(stockage.getItem(CLE_STOCKAGE) ?? "null"));
  } catch {
    return PROFIL_VIDE;
  }
}

export function ecrireProfil(profil: Profil, stockage: Pick<Storage, "setItem"> = localStorage): void {
  try {
    stockage.setItem(CLE_STOCKAGE, JSON.stringify(profil));
  } catch {
    // stockage indisponible : on garde le profil en mémoire pour cette visite
  }
}

/** « python, React ;  linux » -> ["python", "React", "linux"] */
export const decouper = (texte: string): string[] =>
  [...new Set(texte.split(/[,;\n]/).map((x) => x.trim()).filter(Boolean))];

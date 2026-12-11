// Miroir du modèle Python `radar/modeles.py` (format de data/opportunites.json).

export type TypeOpportunite =
  | "hackathon"
  | "ctf"
  | "ia"
  | "data_science"
  | "cloud_devops"
  | "programmation"
  | "universitaire"
  | "appel_a_projets"
  | "innovation"
  | "autre";

export type FormatOpportunite = "en_ligne" | "presentiel" | "hybride" | "inconnu";

export type Statut =
  | "verifie"
  | "a_verifier"
  | "informations_insuffisantes"
  | "suspect"
  | "expire"
  | "annule";

export type TypeSignal = "confirme" | "manque" | "risque";

export interface Signal {
  code: string;
  type: TypeSignal;
  points: number;
  message: string;
}

/** Rapport anti-fraude (radar/antifraude.py). */
export interface Verification {
  score: number;
  signaux: Signal[];
  conclusion: string;
  sources_consultees: string[];
  date: string;
  version_regles: number;
}

export interface Lieu {
  pays: string | null;
  ville: string | null;
  texte: string | null;
}

export interface Opportunite {
  source: string;
  id_source: string;
  titre: string;
  url: string;
  url_officielle: string | null;
  type: TypeOpportunite;
  organisateur: string | null;
  themes: string[];
  description: string | null;
  format: FormatOpportunite;
  lieu: Lieu;
  date_debut: string | null;
  date_fin: string | null;
  date_limite_inscription: string | null;
  /** La source ne donne que des jours, sans heure : afficher la date seule. */
  dates_approximatives: boolean;
  recompenses: string | null;
  frais_participation: string | null;
  eligibilite: string | null;
  statut: Statut;
  doublon_de: string | null;
  verification: Verification | null;
  premiere_detection: string;
  derniere_mise_a_jour: string;
}

export const cle = (o: Opportunite): string => `${o.source}:${o.id_source}`;

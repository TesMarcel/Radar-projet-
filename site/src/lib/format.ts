import { jourDe } from "./filtres";
import type { FormatOpportunite, Opportunite, Statut, TypeOpportunite } from "./types";

export const LIBELLES_TYPE: Record<TypeOpportunite, string> = {
  hackathon: "Hackathon",
  ctf: "CTF / Cybersécurité",
  ia: "Intelligence artificielle",
  data_science: "Data science",
  cloud_devops: "Cloud / DevOps",
  programmation: "Programmation",
  universitaire: "Universitaire",
  appel_a_projets: "Appel à projets",
  innovation: "Innovation",
  autre: "Autre",
};

export const LIBELLES_FORMAT: Record<FormatOpportunite, string> = {
  en_ligne: "En ligne",
  presentiel: "Présentiel",
  hybride: "Hybride",
  inconnu: "Format inconnu",
};

export const LIBELLES_STATUT: Record<Statut, string> = {
  verifie: "Vérifié",
  a_verifier: "À vérifier",
  informations_insuffisantes: "Informations insuffisantes",
  suspect: "Suspect",
  expire: "Expiré",
  annule: "Annulé",
};

/** Date dans le fuseau horaire de l'appareil, ex. « sam. 12 déc., 10:00 ». */
export function formaterDate(iso: string | null, fuseau?: string): string {
  if (!iso) return "Date inconnue";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "Date invalide";
  return new Intl.DateTimeFormat("fr-FR", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: fuseau,
  }).format(date);
}

export function formaterPeriode(o: Opportunite, fuseau?: string): string {
  if (!o.date_debut) return "Dates inconnues";
  if (!o.date_fin) return `À partir du ${formaterDate(o.date_debut, fuseau)}`;
  return `${formaterDate(o.date_debut, fuseau)} → ${formaterDate(o.date_fin, fuseau)}`;
}

/** Délai en jours du calendrier : « aujourd'hui », « demain », « dans 3 jours ». Null si la date est passée. */
export function delai(iso: string | null, maintenant: Date, fuseau?: string): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime()) || date < maintenant) return null;
  const versJour = (d: Date) => Date.parse(`${jourDe(d.toISOString(), fuseau)}T00:00:00Z`);
  const ecart = Math.round((versJour(date) - versJour(maintenant)) / 86_400_000);
  if (ecart === 0) return "aujourd'hui";
  if (ecart === 1) return "demain";
  return `dans ${ecart} jours`;
}

export function lieuLisible(o: Opportunite): string {
  const morceaux = [o.lieu.ville, o.lieu.pays].filter(Boolean);
  return o.lieu.texte ?? (morceaux.length ? morceaux.join(", ") : "");
}

/** N'accepte que les liens web : un lien `javascript:` venu d'une source ne doit jamais devenir cliquable. */
export function lienSur(url: string | null): string | null {
  if (!url) return null;
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
  } catch {
    return null;
  }
}

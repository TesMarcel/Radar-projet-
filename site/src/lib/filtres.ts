import { cle, type FormatOpportunite, type Opportunite, type TypeOpportunite } from "./types";

export type FiltreStatut = "actives" | "verifiees" | "suspectes" | "toutes" | "expirees";
export type Tri = "date" | "recentes" | "pour_moi";

export interface Filtres {
  texte: string;
  type: TypeOpportunite | "tous";
  format: FormatOpportunite | "tous";
  statut: FiltreStatut;
  sauvegardees: boolean;
  compatibles: boolean; // masquer celles qui ne te sont probablement pas accessibles
  tri: Tri;
}

export const FILTRES_PAR_DEFAUT: Filtres = {
  texte: "",
  type: "tous",
  format: "tous",
  statut: "actives",
  sauvegardees: false,
  compatibles: false,
  tri: "date",
};

const JOUR = 86_400_000;

/** Minuscules, sans accents : « Défi IA » est trouvé en tapant « defi ia ». */
export function normaliser(texte: string): string {
  return texte.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
}

export function estActive(o: Opportunite): boolean {
  return o.doublon_de === null && o.statut !== "expire" && o.statut !== "annule";
}

const temps = (iso: string | null): number => (iso ? new Date(iso).getTime() : Number.POSITIVE_INFINITY);

export type TypeEcheance = "inscription" | "debut" | "fin";

export interface Echeance {
  iso: string;
  quoi: TypeEcheance;
}

export const LIBELLES_ECHEANCE: Record<TypeEcheance, string> = {
  inscription: "Fin des inscriptions",
  debut: "Commence",
  fin: "Se termine",
};

/**
 * Prochaine date importante encore à venir : fin des inscriptions, début, ou fin
 * pour un événement déjà en cours. C'est elle qui compte pour l'utilisateur.
 */
export function prochaineEcheance(o: Opportunite, maintenant: Date): Echeance | null {
  const t = maintenant.getTime();
  const candidates: Array<[string | null, TypeEcheance]> = [
    [o.date_limite_inscription, "inscription"],
    [o.date_debut, "debut"],
    [o.date_fin, "fin"],
  ];
  let meilleure: Echeance | null = null;
  for (const [iso, quoi] of candidates) {
    if (iso && temps(iso) >= t && (!meilleure || temps(iso) < temps(meilleure.iso))) meilleure = { iso, quoi };
  }
  return meilleure;
}

export function filtrer(
  liste: Opportunite[],
  f: Filtres,
  favoris: ReadonlySet<string>,
  maintenant: Date = new Date(),
): Opportunite[] {
  const recherche = normaliser(f.texte);
  const resultat = liste.filter((o) => {
    if (o.doublon_de !== null) return false; // les doublons sont affichés dans la fiche principale
    if (f.statut === "actives" && !estActive(o)) return false;
    if (f.statut === "expirees" && o.statut !== "expire") return false;
    if (f.statut === "verifiees" && o.statut !== "verifie") return false;
    if (f.statut === "suspectes" && o.statut !== "suspect") return false;
    if (f.type !== "tous" && o.type !== f.type) return false;
    if (f.format !== "tous" && o.format !== f.format) return false;
    if (f.sauvegardees && !favoris.has(cle(o))) return false;
    if (recherche) {
      const cible = normaliser(
        [o.titre, o.organisateur, o.lieu.texte, o.lieu.ville, o.lieu.pays, o.eligibilite, o.recompenses]
          .filter(Boolean)
          .join(" "),
      );
      if (!recherche.split(/\s+/).every((mot) => cible.includes(mot))) return false;
    }
    return true;
  });

  const echeance = (o: Opportunite) => temps(prochaineEcheance(o, maintenant)?.iso ?? null);
  return resultat.sort((a, b) =>
    f.tri === "recentes"
      ? temps(b.premiere_detection) - temps(a.premiere_detection) || cle(a).localeCompare(cle(b))
      : echeance(a) - echeance(b) || temps(a.date_debut) - temps(b.date_debut) || cle(a).localeCompare(cle(b)),
  );
}

export function doublonsDe(liste: Opportunite[], principale: Opportunite): Opportunite[] {
  const c = cle(principale);
  return liste.filter((o) => o.doublon_de === c);
}

export interface Statistiques {
  actives: number;
  nouvelles7j: number;
  enLigne: number;
  echeances7j: number;
}

export function statistiques(liste: Opportunite[], maintenant: Date): Statistiques {
  const t = maintenant.getTime();
  const dansLes7Jours = (iso: string | null) => {
    const x = temps(iso);
    return x >= t && x < t + 7 * JOUR;
  };
  const actives = liste.filter(estActive);
  return {
    actives: actives.length,
    nouvelles7j: actives.filter((o) => t - temps(o.premiere_detection) < 7 * JOUR).length,
    enLigne: actives.filter((o) => o.format === "en_ligne").length,
    echeances7j: actives.filter((o) => dansLes7Jours(o.date_limite_inscription) || dansLes7Jours(o.date_debut))
      .length,
  };
}

/** Clé du jour (AAAA-MM-JJ) dans le fuseau de l'appareil, ou celui donné. */
export function jourDe(iso: string, fuseau?: string): string {
  // Le format « en-CA » donne directement AAAA-MM-JJ.
  return new Intl.DateTimeFormat("en-CA", { timeZone: fuseau }).format(new Date(iso));
}

export interface EntreeAgenda {
  opportunite: Opportunite;
  echeance: Echeance;
}

/** Agenda : opportunités actives regroupées par jour de leur prochaine échéance. */
export function agenda(liste: Opportunite[], maintenant: Date, fuseau?: string): Array<[string, EntreeAgenda[]]> {
  const groupes = new Map<string, EntreeAgenda[]>();
  liste
    .filter(estActive)
    .map((o) => ({ opportunite: o, echeance: prochaineEcheance(o, maintenant) }))
    .filter((e): e is EntreeAgenda => e.echeance !== null)
    .sort(
      (a, b) =>
        temps(a.echeance.iso) - temps(b.echeance.iso) || cle(a.opportunite).localeCompare(cle(b.opportunite)),
    )
    .forEach((e) => {
      // Dates approximatives : le jour est celui de la source (UTC).
      const jour = jourDe(e.echeance.iso, e.opportunite.dates_approximatives ? "UTC" : fuseau);
      groupes.set(jour, [...(groupes.get(jour) ?? []), e]);
    });
  return [...groupes.entries()];
}

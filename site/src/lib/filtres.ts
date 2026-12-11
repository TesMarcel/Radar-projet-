import { cle, type FormatOpportunite, type Opportunite, type TypeOpportunite } from "./types";

export type FiltreStatut = "actives" | "toutes" | "expirees";
export type Tri = "date" | "recentes";

export interface Filtres {
  texte: string;
  type: TypeOpportunite | "tous";
  format: FormatOpportunite | "tous";
  statut: FiltreStatut;
  sauvegardees: boolean;
  tri: Tri;
}

export const FILTRES_PAR_DEFAUT: Filtres = {
  texte: "",
  type: "tous",
  format: "tous",
  statut: "actives",
  sauvegardees: false,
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

export function filtrer(liste: Opportunite[], f: Filtres, favoris: ReadonlySet<string>): Opportunite[] {
  const recherche = normaliser(f.texte);
  const resultat = liste.filter((o) => {
    if (o.doublon_de !== null) return false; // les doublons sont affichés dans la fiche principale
    if (f.statut === "actives" && !estActive(o)) return false;
    if (f.statut === "expirees" && o.statut !== "expire") return false;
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

  return resultat.sort((a, b) =>
    f.tri === "recentes"
      ? temps(b.premiere_detection) - temps(a.premiere_detection) || cle(a).localeCompare(cle(b))
      : temps(a.date_debut) - temps(b.date_debut) || cle(a).localeCompare(cle(b)),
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

/** Agenda : opportunités actives à venir ou en cours, regroupées par jour de début. */
export function agenda(
  liste: Opportunite[],
  maintenant: Date,
  fuseau?: string,
): Array<[string, Opportunite[]]> {
  const t = maintenant.getTime();
  const groupes = new Map<string, Opportunite[]>();
  liste
    .filter((o) => estActive(o) && o.date_debut && temps(o.date_fin ?? o.date_debut) >= t)
    .sort((a, b) => temps(a.date_debut) - temps(b.date_debut) || cle(a).localeCompare(cle(b)))
    .forEach((o) => {
      const jour = jourDe(o.date_debut as string, fuseau);
      groupes.set(jour, [...(groupes.get(jour) ?? []), o]);
    });
  return [...groupes.entries()];
}

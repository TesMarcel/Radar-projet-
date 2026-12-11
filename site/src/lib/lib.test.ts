import { describe, expect, it } from "vitest";
import { ErreurDonnees, lireDonnees } from "./donnees";
import { basculer, ecrireFavoris, lireFavoris } from "./favoris";
import {
  agenda,
  doublonsDe,
  FILTRES_PAR_DEFAUT,
  filtrer,
  normaliser,
  prochaineEcheance,
  statistiques,
} from "./filtres";
import { delai, formaterDate, formaterPeriode, lienSur } from "./format";
import type { Opportunite } from "./types";

const MAINTENANT = new Date("2026-12-11T12:00:00Z");
const jours = (n: number) => new Date(MAINTENANT.getTime() + n * 86_400_000).toISOString();

function creer(id: string, changements: Partial<Opportunite> = {}): Opportunite {
  return {
    source: "a",
    id_source: id,
    titre: `CTF ${id}`,
    url: `https://exemple.org/${id}`,
    url_officielle: null,
    type: "ctf",
    organisateur: null,
    themes: [],
    description: null,
    format: "en_ligne",
    lieu: { pays: null, ville: null, texte: null },
    date_debut: jours(5),
    date_fin: jours(6),
    date_limite_inscription: null,
    dates_approximatives: false,
    recompenses: null,
    frais_participation: null,
    eligibilite: null,
    statut: "a_verifier",
    doublon_de: null,
    verification: null,
    premiere_detection: jours(-30),
    derniere_mise_a_jour: jours(-30),
    ...changements,
  };
}

describe("lecture des données", () => {
  it("garde les fiches valides et ignore les autres", () => {
    const liste = lireDonnees({ version: 1, opportunites: [creer("1"), { titre: "incomplète" }, null, "x"] });
    expect(liste.map((o) => o.id_source)).toEqual(["1"]);
  });

  it("complète les champs absents d'un fichier plus ancien (sinon tout serait masqué)", () => {
    const ancienne: Record<string, unknown> = { ...creer("1") };
    delete ancienne.doublon_de;
    delete ancienne.url_officielle;
    const [o] = lireDonnees({ version: 1, opportunites: [ancienne] });
    expect(o!.doublon_de).toBeNull();
    expect(o!.url_officielle).toBeNull();
    expect(filtrer([o!], FILTRES_PAR_DEFAUT, new Set())).toHaveLength(1);
  });

  it("ignore un rapport de vérification mal formé", () => {
    const [ok] = lireDonnees({
      version: 1,
      opportunites: [
        creer("1", {
          verification: {
            score: 80, signaux: [{ code: "x", type: "confirme", points: 5, message: "ok" }],
            conclusion: "c", sources_consultees: [], date: "2026-12-11T00:00:00Z", version_regles: 1,
          },
        }),
      ],
    });
    expect(ok!.verification?.score).toBe(80);
    const [ko] = lireDonnees({ version: 1, opportunites: [{ ...creer("2"), verification: { score: 900 } }] });
    expect(ko!.verification).toBeNull();
  });

  it("filtre vérifiées et suspectes", () => {
    const l = [creer("1", { statut: "verifie" }), creer("2", { statut: "suspect" }), creer("3")];
    const ids = (statut: "verifiees" | "suspectes") =>
      filtrer(l, { ...FILTRES_PAR_DEFAUT, statut }, new Set(), MAINTENANT).map((o) => o.id_source);
    expect(ids("verifiees")).toEqual(["1"]);
    expect(ids("suspectes")).toEqual(["2"]);
  });

  it("refuse un fichier inattendu", () => {
    expect(() => lireDonnees({ version: 2, opportunites: [] })).toThrow(ErreurDonnees);
    expect(() => lireDonnees(null)).toThrow(ErreurDonnees);
    expect(() => lireDonnees({ version: 1 })).toThrow(ErreurDonnees);
  });
});

describe("filtres", () => {
  const liste = [
    creer("1", { titre: "Défi IA Douala", type: "ia", format: "presentiel", date_debut: jours(10) }),
    creer("2", { date_debut: jours(2) }),
    creer("3", { statut: "expire" }),
    creer("4", { doublon_de: "a:2" }),
    creer("5", { statut: "annule" }),
  ];

  it("par défaut : seulement les actives, sans doublons, triées par date", () => {
    expect(filtrer(liste, FILTRES_PAR_DEFAUT, new Set()).map((o) => o.id_source)).toEqual(["2", "1"]);
  });

  it("recherche sans accents ni majuscules, sur plusieurs mots", () => {
    const f = { ...FILTRES_PAR_DEFAUT, texte: "defi  DOUALA" };
    expect(filtrer(liste, f, new Set()).map((o) => o.id_source)).toEqual(["1"]);
  });

  it("par type, format, statut et sauvegardes", () => {
    const ids = (f: Partial<typeof FILTRES_PAR_DEFAUT>, favoris = new Set<string>()) =>
      filtrer(liste, { ...FILTRES_PAR_DEFAUT, ...f }, favoris).map((o) => o.id_source);
    expect(ids({ type: "ia" })).toEqual(["1"]);
    expect(ids({ format: "presentiel" })).toEqual(["1"]);
    expect(ids({ statut: "expirees" })).toEqual(["3"]);
    expect(ids({ statut: "toutes" }).sort()).toEqual(["1", "2", "3", "5"]);
    expect(ids({ sauvegardees: true }, new Set(["a:1"]))).toEqual(["1"]);
  });

  it("tri par détection la plus récente", () => {
    const l = [creer("1", { premiere_detection: jours(-5) }), creer("2", { premiere_detection: jours(-1) })];
    expect(filtrer(l, { ...FILTRES_PAR_DEFAUT, tri: "recentes" }, new Set()).map((o) => o.id_source)).toEqual([
      "2",
      "1",
    ]);
  });

  it("retrouve les doublons d'une fiche", () => {
    expect(doublonsDe(liste, liste[1]!).map((o) => o.id_source)).toEqual(["4"]);
  });

  it("normalise le texte", () => {
    expect(normaliser("  Éditïon ÉTÉ ")).toBe("edition ete");
  });
});

describe("statistiques et agenda", () => {
  it("compte les opportunités actives", () => {
    const liste = [
      creer("1", { date_debut: jours(3), premiere_detection: jours(-1) }),
      creer("2", { date_debut: jours(20), format: "presentiel" }),
      creer("3", { statut: "expire" }),
    ];
    expect(statistiques(liste, MAINTENANT)).toEqual({ actives: 2, nouvelles7j: 1, enLigne: 1, echeances7j: 1 });
  });

  it("regroupe par prochaine échéance : un événement en cours apparaît à sa date de fin", () => {
    const liste = [
      creer("1", { date_debut: "2026-12-15T09:00:00Z", date_fin: "2026-12-16T09:00:00Z" }),
      creer("2", { date_debut: "2026-12-15T18:00:00Z", date_fin: "2026-12-16T09:00:00Z" }),
      creer("3", { date_debut: "2026-02-10T09:00:00Z", date_fin: "2026-12-12T09:00:00Z" }), // en cours
      creer("4", { date_debut: "2026-12-01T09:00:00Z", date_fin: "2026-12-02T09:00:00Z" }), // passé
    ];
    const resultat = agenda(liste, MAINTENANT, "UTC").map(([j, l]) => [
      j,
      l.map((e) => `${e.opportunite.id_source}:${e.echeance.quoi}`),
    ]);
    expect(resultat).toEqual([
      ["2026-12-12", ["3:fin"]],
      ["2026-12-15", ["1:debut", "2:debut"]],
    ]);
  });

  it("la fin des inscriptions passe avant le début", () => {
    const o = creer("1", { date_limite_inscription: jours(2), date_debut: jours(5) });
    expect(prochaineEcheance(o, MAINTENANT)).toEqual({ iso: jours(2), quoi: "inscription" });
    expect(prochaineEcheance(creer("2", { date_debut: jours(-5), date_fin: jours(-1) }), MAINTENANT)).toBeNull();
  });

  it("trie par prochaine échéance", () => {
    const l = [
      creer("ancien-en-cours", { date_debut: jours(-200), date_fin: jours(20) }),
      creer("bientot", { date_debut: jours(3), date_fin: jours(4) }),
    ];
    expect(filtrer(l, FILTRES_PAR_DEFAUT, new Set(), MAINTENANT).map((o) => o.id_source)).toEqual([
      "bientot",
      "ancien-en-cours",
    ]);
  });
});

describe("mise en forme", () => {
  it("affiche les dates en français dans le fuseau demandé", () => {
    expect(formaterDate("2026-12-12T09:00:00Z", "Africa/Douala")).toContain("10:00");
    expect(formaterDate(null)).toBe("Date inconnue");
    expect(formaterDate("n'importe quoi")).toBe("Date invalide");
  });

  it("n'invente pas d'heure pour les dates approximatives", () => {
    const o = creer("1", {
      dates_approximatives: true,
      date_debut: "2026-12-20T00:00:00Z",
      date_fin: "2026-12-31T23:59:00Z",
    });
    const texte = formaterPeriode(o, "Africa/Douala");
    expect(texte).toContain("20 déc.");
    expect(texte).toContain("31 déc."); // pas « 1 janv. » à cause du décalage horaire
    expect(texte).not.toMatch(/\d{2}:\d{2}/);
  });

  it("calcule le délai en jours du calendrier", () => {
    // MAINTENANT = 11/12 à 12:00 UTC
    expect(delai("2026-12-11T23:00:00Z", MAINTENANT, "UTC")).toBe("aujourd'hui");
    expect(delai("2026-12-12T02:00:00Z", MAINTENANT, "UTC")).toBe("demain"); // moins de 24 h, mais demain
    expect(delai(jours(3), MAINTENANT, "UTC")).toBe("dans 3 jours");
    expect(delai(jours(-1), MAINTENANT, "UTC")).toBeNull();
    expect(delai("2026-12-11T23:30:00Z", MAINTENANT, "Africa/Douala")).toBe("demain"); // 00:30 à Douala
  });

  it("n'accepte que les liens web", () => {
    expect(lienSur("https://ctftime.org/event/1/")).toBe("https://ctftime.org/event/1/");
    expect(lienSur("javascript:alert(1)")).toBeNull();
    expect(lienSur("data:text/html,<script>")).toBeNull();
    expect(lienSur("pas une url")).toBeNull();
    expect(lienSur(null)).toBeNull();
  });
});

describe("sauvegardes", () => {
  const faux = () => {
    const memoire = new Map<string, string>();
    return {
      getItem: (k: string) => memoire.get(k) ?? null,
      setItem: (k: string, v: string) => void memoire.set(k, v),
    };
  };

  it("aller-retour et bascule", () => {
    const stockage = faux();
    let favoris = basculer(new Set(), "a:1");
    favoris = basculer(favoris, "a:2");
    favoris = basculer(favoris, "a:1");
    ecrireFavoris(favoris, stockage);
    expect([...lireFavoris(stockage)]).toEqual(["a:2"]);
  });

  it("résiste à un stockage corrompu", () => {
    const stockage = faux();
    stockage.setItem("hackathon-radar:favoris", "{pas du json");
    expect(lireFavoris(stockage).size).toBe(0);
  });
});

import { describe, expect, it } from "vitest";
import { classer, noter } from "./classement";
import { compatibilite, competencesRequises, possede } from "./compatibilite";
import { decouper, ecrireProfil, lireProfil, normaliserProfil, PROFIL_VIDE, type Profil } from "./profil";
import type { Opportunite } from "./types";

const MAINTENANT = new Date("2026-12-11T12:00:00Z");
const jours = (n: number) => new Date(MAINTENANT.getTime() + n * 86_400_000).toISOString();

function creer(id: string, c: Partial<Opportunite> = {}): Opportunite {
  return {
    source: "devpost", id_source: id, titre: `Hackathon ${id}`, url: `https://exemple.org/${id}`,
    url_officielle: null, type: "hackathon", organisateur: null, themes: [], description: null,
    format: "en_ligne", lieu: { pays: null, ville: null, texte: null }, date_debut: jours(5), date_fin: jours(10),
    date_limite_inscription: null, dates_approximatives: false, recompenses: null, frais_participation: null,
    eligibilite: null, statut: "a_verifier", doublon_de: null, verification: null,
    premiere_detection: jours(-1), derniere_mise_a_jour: jours(-1), ...c,
  };
}

const profil = (c: Partial<Profil> = {}): Profil => ({
  ...PROFIL_VIDE,
  competences: ["Python", "React", "Linux"],
  domaines: ["ia", "hackathon"],
  ...c,
});

describe("compétences", () => {
  it("déduit les compétences des thèmes et du type", () => {
    expect(competencesRequises(creer("1", { themes: ["Machine Learning/AI", "Web"] }))).toEqual([
      "Python", "Machine learning", "JavaScript", "HTML/CSS",
    ]);
    expect(competencesRequises(creer("2", { type: "ctf", themes: ["Jeopardy"] }))).toEqual([
      "Linux", "Réseau", "Python", "Cybersécurité",
    ]);
  });

  it("reconnaît les équivalences (React couvre JavaScript, TensorFlow couvre le ML)", () => {
    const p = profil({ competences: ["react", "TensorFlow"] });
    expect(possede(p, "JavaScript")).toBe(true);
    expect(possede(p, "Machine learning")).toBe(true);
    expect(possede(p, "SQL")).toBe(false);
  });

  it("ne confond pas « ui » avec un mot qui le contient", () => {
    expect(competencesRequises(creer("1", { themes: ["Building tools"] }))).toEqual([]);
  });
});

describe("compatibilité", () => {
  it("liste ce qui correspond et ce qui manque, avec une recommandation", () => {
    const c = compatibilite(profil(), creer("1", { themes: ["Machine Learning/AI", "Web"] }));
    expect(c.correspondantes).toEqual(["Python", "JavaScript"]);
    expect(c.manquantes).toEqual(["Machine learning", "HTML/CSS"]);
    expect(c.accessible).toBe(true);
    expect(c.recommandation).toMatch(/Machine learning/);
  });

  it("présentiel inaccessible si l'on ne participe qu'en ligne", () => {
    const c = compatibilite(profil(), creer("1", { format: "presentiel", lieu: { pays: "CA", ville: "Toronto", texte: null } }));
    expect(c.accessible).toBe(false);
    expect(c.score).toBeLessThanOrEqual(20);
  });

  it("présentiel accessible dans un pays indiqué (codes ISO et villes reconnus)", () => {
    const p = profil({ deplacement: "pays", pays: ["Cameroun", "Canada"] });
    expect(compatibilite(p, creer("1", { format: "presentiel", lieu: { pays: "CA", ville: "Toronto", texte: null } })).accessible).toBe(true);
    expect(compatibilite(p, creer("2", { format: "presentiel", lieu: { pays: null, ville: null, texte: "Douala" } })).accessible).toBe(true);
    expect(compatibilite(p, creer("3", { format: "presentiel", lieu: { pays: "IN", ville: "Chennai", texte: null } })).accessible).toBe(false);
    // « ca » ne doit pas être trouvé à l'intérieur d'un autre mot
    expect(compatibilite(p, creer("4", { format: "presentiel", lieu: { pays: null, ville: null, texte: "Jamaica" } })).accessible).toBe(false);
  });

  it("conditions d'éligibilité", () => {
    const pro = profil({ statut: "autre" });
    expect(compatibilite(pro, creer("1", { eligibilite: "Réservé aux étudiants / universitaires" })).conditionsNonRemplies)
      .toEqual(["Réservé aux étudiants"]);
    expect(compatibilite(profil(), creer("2", { eligibilite: "Sur invitation : UMD students only" })).accessible).toBe(false);
    expect(compatibilite(profil(), creer("3", { eligibilite: "Sur qualification préalable" })).difficultes).toHaveLength(1);
  });

  it("valorise les événements pour débutants si l'on est débutant", () => {
    const c = compatibilite(profil({ niveau: "debutant" }), creer("1", { themes: ["Beginner Friendly"] }));
    expect(c.pointsForts).toContain("Annoncée comme adaptée aux débutants");
  });
});

describe("classement", () => {
  it("place en tête ce qui correspond aux priorités, explique pourquoi", () => {
    const liste = [
      creer("ia", { type: "ia", themes: ["Machine Learning/AI"], verification: { score: 80, signaux: [], conclusion: "", sources_consultees: [], date: jours(0), version_regles: 1 } }),
      creer("design", { type: "autre", themes: ["Design"] }),
      creer("loin", { format: "presentiel", lieu: { pays: "US", ville: "Boston", texte: null } }),
    ];
    const r = classer(profil(), liste, MAINTENANT);
    expect(r.map((c) => c.opportunite.id_source)).toEqual(["ia", "design", "loin"]);
    expect(r[0]!.raisons.length).toBeGreaterThan(0);
    expect(r[2]!.note).toBeLessThanOrEqual(25); // non accessible : jamais en tête
  });

  it("une suspecte n'est jamais recommandée", () => {
    expect(noter(profil(), creer("1", { type: "ia", statut: "suspect" }), MAINTENANT).note).toBeLessThanOrEqual(10);
  });

  it("les priorités changent le classement", () => {
    const argent = creer("argent", { recompenses: "$10,000 en espèces", type: "autre" });
    const ia = creer("ia", { type: "ia" });
    const p = profil({ priorites: { confiance: 0, competences: 0, domaines: 0, accessibilite: 0, recompenses: 3, urgence: 0 } });
    expect(classer(p, [ia, argent], MAINTENANT)[0]!.opportunite.id_source).toBe("argent");
    const q = profil({ priorites: { confiance: 0, competences: 0, domaines: 3, accessibilite: 0, recompenses: 0, urgence: 0 } });
    expect(classer(q, [argent, ia], MAINTENANT)[0]!.opportunite.id_source).toBe("ia");
  });
});

describe("profil", () => {
  it("découpe la saisie libre", () => {
    expect(decouper(" Python, React ;  linux\nPython ")).toEqual(["Python", "React", "linux"]);
  });

  it("aller-retour dans le stockage du navigateur", () => {
    const memoire = new Map<string, string>();
    const stockage = { getItem: (k: string) => memoire.get(k) ?? null, setItem: (k: string, v: string) => void memoire.set(k, v) };
    ecrireProfil(profil(), stockage);
    expect(lireProfil(stockage)).toEqual(profil());
  });

  it("résiste à un profil abîmé ou piégé", () => {
    const p = normaliserProfil({ competences: ["ok", 42, "", null], niveau: "expert", priorites: { confiance: 99 } });
    expect(p.competences).toEqual(["ok"]);
    expect(p.niveau).toBe("intermediaire");
    expect(p.priorites.confiance).toBe(2);
    expect(normaliserProfil("n'importe quoi")).toEqual(PROFIL_VIDE);
  });
});

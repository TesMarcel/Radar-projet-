// Compatibilité technique entre le profil et une opportunité (cahier des charges, section 7).
// Règles simples et explicables. Ce n'est PAS une probabilité de victoire.

import { normaliser } from "./filtres";
import { LIBELLES_TYPE } from "./format";
import type { Profil } from "./profil";
import type { Opportunite, TypeOpportunite } from "./types";

export interface Compatibilite {
  score: number; // 0 à 100
  correspondantes: string[];
  manquantes: string[];
  conditionsNonRemplies: string[];
  difficultes: string[];
  pointsForts: string[];
  accessible: boolean; // lieu et conditions a priori compatibles
  recommandation: string;
}

// Compétences habituellement utiles selon le type d'opportunité.
const PAR_TYPE: Partial<Record<TypeOpportunite, string[]>> = {
  ctf: ["Linux", "Réseau", "Python", "Cybersécurité"],
  ia: ["Python", "Machine learning"],
  data_science: ["Python", "Machine learning", "Pandas"],
  cloud_devops: ["Docker", "Linux", "Cloud"],
  programmation: ["Algorithmique"],
};

// Compétences associées aux thèmes annoncés par les sources (Devpost, MLH, CTFtime).
const PAR_THEME: Array<[RegExp, string[]]> = [
  [/machine learning|\bai\b|artificial intelligence|llm|gen ?ai/i, ["Python", "Machine learning"]],
  [/data|analytics/i, ["Python", "SQL"]],
  [/\bweb\b/i, ["JavaScript", "HTML/CSS"]],
  [/mobile/i, ["Mobile (Android/iOS)"]],
  [/database/i, ["SQL"]],
  [/hardware|iot/i, ["Électronique", "Arduino"]],
  [/ar\/vr|virtual reality|augmented/i, ["Unity", "3D"]],
  [/blockchain|web3|crypto/i, ["Blockchain"]],
  [/design|\bui\b|\bux\b/i, ["UI/UX"]],
  [/cyber|security|jeopardy|attack-defen/i, ["Cybersécurité"]],
  [/devops|cloud/i, ["Docker", "Cloud"]],
  [/game/i, ["Développement de jeux"]],
  [/low\/no code/i, ["No-code"]],
];

// Équivalences : « Machine learning » est couvert par « ML », « TensorFlow »… dans le profil.
const SYNONYMES: Record<string, string[]> = {
  "machine learning": ["ml", "machine learning", "deep learning", "tensorflow", "pytorch", "scikit-learn", "ia", "ai", "intelligence artificielle"],
  "javascript": ["javascript", "js", "typescript", "react", "vue", "angular", "node", "nodejs", "next.js"],
  "html/css": ["html", "css", "tailwind", "html/css"],
  "python": ["python", "django", "flask", "fastapi", "pandas", "numpy"],
  "pandas": ["pandas"],
  "sql": ["sql", "postgresql", "mysql", "sqlite", "mongodb", "base de donnees"],
  "linux": ["linux", "bash", "shell", "unix"],
  "reseau": ["reseau", "reseaux", "network", "tcp/ip", "wireshark"],
  "cybersecurite": ["cybersecurite", "securite", "security", "pentest", "ctf", "reverse", "cryptographie"],
  "docker": ["docker", "kubernetes", "conteneurs"],
  "cloud": ["cloud", "aws", "azure", "gcp", "google cloud"],
  "mobile (android/ios)": ["android", "ios", "flutter", "kotlin", "swift", "react native", "mobile"],
  "electronique": ["electronique", "arduino", "raspberry pi", "embarque", "iot"],
  "arduino": ["arduino", "raspberry pi", "embarque"],
  "unity": ["unity", "unreal", "godot"],
  "3d": ["3d", "blender", "unity"],
  "ui/ux": ["ui/ux", "ui", "ux", "figma", "design"],
  "algorithmique": ["algorithmique", "algorithmes", "c++", "java", "competitive programming"],
  "blockchain": ["blockchain", "solidity", "web3", "ethereum"],
  "developpement de jeux": ["unity", "godot", "unreal", "jeux video", "game dev"],
  "no-code": ["no-code", "low-code", "bubble", "airtable"],
};

// Noms de pays reconnus dans les lieux (codes ISO de MLH ou texte libre).
const PAYS: Record<string, string[]> = {
  cameroun: ["cameroun", "cameroon", "cm", "yaounde", "douala"],
  france: ["france", "fr", "paris"],
  canada: ["canada", "ca"],
  "etats-unis": ["etats-unis", "usa", "united states", "us"],
  "royaume-uni": ["royaume-uni", "united kingdom", "uk", "gb", "england", "london"],
  allemagne: ["allemagne", "germany", "de"],
  inde: ["inde", "india", "in"],
  nigeria: ["nigeria", "ng", "lagos"],
  senegal: ["senegal", "sn", "dakar"],
  "cote d'ivoire": ["cote d'ivoire", "ivory coast", "ci", "abidjan"],
  maroc: ["maroc", "morocco", "ma"],
  tunisie: ["tunisie", "tunisia", "tn", "tunis"],
  algerie: ["algerie", "algeria", "dz", "alger", "algiers"],
  belgique: ["belgique", "belgium", "be"],
  suisse: ["suisse", "switzerland", "ch"],
};

const variantesPays = (pays: string): string[] => {
  const n = normaliser(pays);
  return PAYS[n] ?? [n];
};

export function competencesRequises(o: Opportunite): string[] {
  const liste = [...(PAR_TYPE[o.type] ?? [])];
  for (const theme of o.themes) {
    for (const [motif, competences] of PAR_THEME) if (motif.test(theme)) liste.push(...competences);
  }
  return [...new Set(liste)];
}

export function possede(profil: Profil, competence: string): boolean {
  const n = normaliser(competence);
  const acceptees = SYNONYMES[n] ?? [n];
  return profil.competences.some((c) => acceptees.includes(normaliser(c)));
}

function lieuAccessible(profil: Profil, o: Opportunite): boolean | null {
  if (o.format === "en_ligne") return true;
  if (profil.deplacement === "partout") return true;
  if (profil.deplacement === "en_ligne") return false;
  const lieu = normaliser([o.lieu.texte, o.lieu.ville, o.lieu.pays].filter(Boolean).join(" "));
  if (!lieu) return null; // lieu inconnu
  const mots = new Set(lieu.split(/[^a-z0-9'-]+/));
  return profil.pays.some((p) => variantesPays(p).some((v) => (v.length <= 2 ? mots.has(v) : lieu.includes(v))));
}

export function compatibilite(profil: Profil, o: Opportunite): Compatibilite {
  const conditionsNonRemplies: string[] = [];
  const difficultes: string[] = [];
  const pointsForts: string[] = [];

  // 1. Lieu et déplacement
  const lieuOk = lieuAccessible(profil, o);
  if (o.format === "en_ligne") pointsForts.push("En ligne : accessible depuis chez toi");
  else if (lieuOk === false)
    conditionsNonRemplies.push(
      profil.deplacement === "en_ligne"
        ? "Se déroule en présentiel, or tu as indiqué ne participer qu'en ligne"
        : "Se déroule en présentiel hors des pays où tu peux te rendre",
    );
  else if (lieuOk === null) difficultes.push("Lieu non précisé : à vérifier sur l'annonce");
  else pointsForts.push("Présentiel dans un pays que tu as indiqué comme accessible");

  // 2. Conditions d'éligibilité
  const elig = normaliser(o.eligibilite ?? "");
  if (/etudiant|universitaire/.test(elig) && profil.statut !== "etudiant")
    conditionsNonRemplies.push("Réservé aux étudiants");
  if (/lyceen/.test(elig) && profil.statut !== "lyceen") conditionsNonRemplies.push("Réservé aux lycéens");
  if (/invitation/.test(elig)) conditionsNonRemplies.push(`Sur invitation : ${o.eligibilite}`);
  if (/qualification/.test(elig)) difficultes.push("Participation sur qualification préalable");
  if (/acces restreint|code d'acces/.test(elig)) difficultes.push("Accès restreint : conditions à lire sur la page");
  if (o.frais_participation) difficultes.push(`Frais de participation : ${o.frais_participation}`);

  // 3. Niveau
  const debutants = /debutant/.test(elig) || o.themes.some((t) => /beginner/i.test(t));
  if (debutants && profil.niveau === "debutant") pointsForts.push("Annoncée comme adaptée aux débutants");
  if (/final/i.test(o.titre) && profil.niveau !== "avance")
    difficultes.push("Finale : en général réservée aux équipes qualifiées et d'un bon niveau");

  // 4. Domaines préférés
  const domaineAime = profil.domaines.includes(o.type);
  if (domaineAime) pointsForts.push(`Dans un domaine que tu préfères : ${LIBELLES_TYPE[o.type]}`);

  // 5. Compétences
  const requises = competencesRequises(o);
  const correspondantes = requises.filter((c) => possede(profil, c));
  const manquantes = requises.filter((c) => !possede(profil, c));

  // Score : compétences (50) + domaine (25) + niveau/accessibilité (25), plafonné si non éligible.
  const partCompetences = requises.length ? (50 * correspondantes.length) / requises.length : 25;
  let score = partCompetences + (domaineAime ? 25 : profil.domaines.length ? 5 : 12) + 25;
  score -= 8 * difficultes.length;
  if (debutants && profil.niveau === "debutant") score += 5;
  const accessible = conditionsNonRemplies.length === 0;
  if (!accessible) score = Math.min(score, 20);
  score = Math.round(Math.max(0, Math.min(100, score)));

  let recommandation: string;
  if (!accessible) recommandation = `Probablement pas pour toi : ${conditionsNonRemplies[0]!.toLowerCase()}.`;
  else if (score >= 75)
    recommandation =
      `Très compatible${correspondantes.length ? ` : tu maîtrises ${correspondantes.join(", ")}` : ""}` +
      (manquantes.length ? ` (à compléter : ${manquantes.join(", ")}).` : ".");
  else if (score >= 50)
    recommandation = manquantes.length
      ? `Compatible : il te faudra peut-être ${manquantes.join(", ")}, ou une équipe qui les maîtrise.`
      : "Compatible : rien de bloquant identifié.";
  else
    recommandation = manquantes.length
      ? `Peu compatible pour l'instant : demande surtout ${manquantes.join(", ")}.`
      : "Peu compatible avec ton profil actuel.";

  return { score, correspondantes, manquantes, conditionsNonRemplies, difficultes, pointsForts, accessible, recommandation };
}

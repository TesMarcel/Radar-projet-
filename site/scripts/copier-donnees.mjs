// Copie data/opportunites.json (produit par le radar) dans le site.
// Le site n'a pas de serveur : il lit simplement ce fichier.
import { copyFileSync, existsSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ici = dirname(fileURLToPath(import.meta.url));
const source = resolve(ici, "../../data/opportunites.json");
const cible = resolve(ici, "../public/data/opportunites.json");

mkdirSync(dirname(cible), { recursive: true });
if (existsSync(source)) {
  copyFileSync(source, cible);
  console.log("Données copiées dans le site.");
} else {
  writeFileSync(cible, JSON.stringify({ version: 1, nombre: 0, opportunites: [] }) + "\n");
  console.log("Pas encore de données : le site affichera une liste vide.");
}

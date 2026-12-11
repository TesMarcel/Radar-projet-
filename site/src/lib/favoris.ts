// Opportunités sauvegardées : gardées uniquement dans ce navigateur (localStorage),
// jamais envoyées en ligne. Chaque appareil a donc sa propre liste.

const CLE_STOCKAGE = "hackathon-radar:favoris";

export function lireFavoris(stockage: Pick<Storage, "getItem"> = localStorage): Set<string> {
  try {
    const brut = JSON.parse(stockage.getItem(CLE_STOCKAGE) ?? "[]");
    return new Set(Array.isArray(brut) ? brut.filter((x): x is string => typeof x === "string") : []);
  } catch {
    return new Set();
  }
}

export function ecrireFavoris(favoris: Set<string>, stockage: Pick<Storage, "setItem"> = localStorage): void {
  try {
    stockage.setItem(CLE_STOCKAGE, JSON.stringify([...favoris].sort()));
  } catch {
    // Stockage plein ou désactivé (navigation privée) : on ignore, sans planter le site.
  }
}

export function basculer(favoris: Set<string>, cle: string): Set<string> {
  const copie = new Set(favoris);
  if (copie.has(cle)) copie.delete(cle);
  else copie.add(cle);
  return copie;
}

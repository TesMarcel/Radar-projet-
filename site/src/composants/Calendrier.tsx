import { agenda, LIBELLES_ECHEANCE } from "../lib/filtres";
import { formaterPeriode, LIBELLES_FORMAT } from "../lib/format";
import { cle, type Opportunite } from "../lib/types";

interface Props {
  opportunites: Opportunite[];
  maintenant: Date;
  favoris: ReadonlySet<string>;
  onOuvrir: (o: Opportunite) => void;
}

// « samedi 12 décembre 2026 » -> « Samedi 12 décembre 2026 » (majuscule au premier mot seulement).
const titreJour = (jour: string) => {
  const texte = new Intl.DateTimeFormat("fr-FR", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(`${jour}T12:00:00`));
  return texte.charAt(0).toUpperCase() + texte.slice(1);
};

export function Calendrier({ opportunites, maintenant, favoris, onOuvrir }: Props) {
  const jours = agenda(opportunites, maintenant);
  if (jours.length === 0) {
    return <p className="py-12 text-center text-slate-400">Aucune opportunité à venir.</p>;
  }
  return (
    <ol className="space-y-6">
      {jours.map(([jour, liste]) => (
        <li key={jour} className="grid gap-3 sm:grid-cols-[12rem_1fr]">
          <h3 className="pt-2 text-sm font-semibold text-emerald-300">{titreJour(jour)}</h3>
          <ul className="space-y-2">
            {liste.map(({ opportunite: o, echeance }) => (
              <li key={cle(o)}>
                <button
                  type="button"
                  onClick={() => onOuvrir(o)}
                  className="flex w-full flex-col gap-0.5 rounded-lg border border-slate-800 bg-slate-900/60 px-4 py-3 text-left transition hover:border-emerald-500/50 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                >
                  <span className={`text-xs font-medium ${echeance.quoi === "debut" ? "text-emerald-300" : "text-amber-300"}`}>
                    {LIBELLES_ECHEANCE[echeance.quoi]}
                  </span>
                  <span className="font-medium text-slate-50">
                    {favoris.has(cle(o)) && <span className="mr-1 text-amber-300">★</span>}
                    {o.titre}
                  </span>
                  <span className="text-sm text-slate-400">
                    {LIBELLES_FORMAT[o.format]} · {formaterPeriode(o)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ol>
  );
}

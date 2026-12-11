import type { Classement } from "../lib/classement";
import { couleurScore } from "./Rapport";

function Liste({ titre, elements, couleur }: { titre: string; elements: string[]; couleur: string }) {
  if (elements.length === 0) return null;
  return (
    <div>
      <h4 className={`mb-1 text-xs font-semibold uppercase tracking-wide ${couleur}`}>{titre}</h4>
      <ul className="list-inside list-disc space-y-0.5 text-sm text-slate-300">
        {elements.map((e) => (
          <li key={e}>{e}</li>
        ))}
      </ul>
    </div>
  );
}

export function SectionCompatibilite({ classement, onOuvrirProfil }: {
  classement: Classement | null;
  onOuvrirProfil: () => void;
}) {
  if (!classement) {
    return (
      <section className="rounded-xl border border-dashed border-slate-700 p-4 text-sm text-slate-400">
        Remplis{" "}
        <button type="button" onClick={onOuvrirProfil} className="text-emerald-300 underline">
          ton profil
        </button>{" "}
        pour voir si cette opportunité te correspond.
      </section>
    );
  }
  const { compat: c, note, raisons } = classement;
  return (
    <section aria-labelledby="compat-titre" className="space-y-4 rounded-xl border border-slate-800 bg-slate-950/40 p-4">
      <div className="flex items-baseline justify-between gap-3">
        <h3 id="compat-titre" className="text-sm font-semibold text-slate-200">
          Compatibilité avec ton profil
        </h3>
        <p className="text-2xl font-semibold tabular-nums text-slate-50">
          {c.score}
          <span className="text-sm font-normal text-slate-400">/100</span>
        </p>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-800" role="meter" aria-label="Compatibilité"
        aria-valuemin={0} aria-valuemax={100} aria-valuenow={c.score}>
        <div className={`h-full ${couleurScore(c.score)}`} style={{ width: `${c.score}%` }} />
      </div>
      <p className="text-sm text-slate-200">{c.recommandation}</p>

      <Liste titre="✅ Points forts" elements={c.pointsForts} couleur="text-emerald-300" />
      <Liste titre="🧰 Compétences que tu as" elements={c.correspondantes} couleur="text-emerald-300" />
      <Liste titre="📚 Compétences à acquérir (ou à trouver dans l'équipe)" elements={c.manquantes} couleur="text-sky-300" />
      <Liste titre="⛔ Conditions non remplies" elements={c.conditionsNonRemplies} couleur="text-red-300" />
      <Liste titre="⚠️ Difficultés possibles" elements={c.difficultes} couleur="text-amber-300" />

      <div className="border-t border-slate-800 pt-3 text-sm text-slate-300">
        <p>
          <span className="font-semibold text-slate-200">Classement « Pour moi » : {note}/100</span>
          {raisons.length > 0 && <> — surtout grâce à : {raisons.join(", ").toLowerCase()}.</>}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Compatibilité technique estimée par des règles simples à partir des thèmes annoncés. Ce n'est pas une
          probabilité de victoire.
        </p>
      </div>
    </section>
  );
}

import { formaterDate, lienSur } from "../lib/format";
import type { Signal, TypeSignal, Verification } from "../lib/types";

const SECTIONS: Array<{ type: TypeSignal; titre: string; icone: string; couleur: string }> = [
  { type: "confirme", titre: "Éléments confirmés", icone: "✅", couleur: "text-emerald-300" },
  { type: "manque", titre: "Informations manquantes", icone: "❔", couleur: "text-slate-300" },
  { type: "risque", titre: "Signaux de risque", icone: "⚠️", couleur: "text-amber-300" },
];

export function couleurScore(score: number): string {
  if (score >= 75) return "bg-emerald-400";
  if (score >= 50) return "bg-sky-400";
  if (score >= 30) return "bg-amber-400";
  return "bg-red-400";
}

function Points({ s }: { s: Signal }) {
  if (s.points === 0) return null;
  return (
    <span className={`ml-2 tabular-nums text-xs ${s.points > 0 ? "text-emerald-400" : "text-red-400"}`}>
      {s.points > 0 ? `+${s.points}` : s.points}
    </span>
  );
}

export function Rapport({ verification: v }: { verification: Verification | null }) {
  if (!v) {
    return <p className="text-sm text-slate-400">Pas encore de vérification pour cette opportunité.</p>;
  }
  return (
    <section aria-labelledby="rapport-titre" className="space-y-4 rounded-xl border border-slate-800 bg-slate-950/40 p-4">
      <div className="flex items-baseline justify-between gap-3">
        <h3 id="rapport-titre" className="text-sm font-semibold text-slate-200">
          Rapport de vérification
        </h3>
        <p className="text-2xl font-semibold tabular-nums text-slate-50">
          {v.score}
          <span className="text-sm font-normal text-slate-400">/100</span>
        </p>
      </div>
      <div
        className="h-2 overflow-hidden rounded-full bg-slate-800"
        role="meter"
        aria-label="Score de confiance"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={v.score}
      >
        <div className={`h-full ${couleurScore(v.score)}`} style={{ width: `${v.score}%` }} />
      </div>
      <p className="text-sm text-slate-200">{v.conclusion}</p>

      {SECTIONS.map(({ type, titre, icone, couleur }) => {
        const signaux = v.signaux.filter((s) => s.type === type);
        if (signaux.length === 0) return null;
        return (
          <div key={type}>
            <h4 className={`mb-1 text-xs font-semibold uppercase tracking-wide ${couleur}`}>
              {icone} {titre}
            </h4>
            <ul className="space-y-1 text-sm text-slate-300">
              {signaux.map((s) => (
                <li key={s.code}>
                  {s.message}
                  <Points s={s} />
                </li>
              ))}
            </ul>
          </div>
        );
      })}

      <div className="space-y-1 border-t border-slate-800 pt-3 text-xs text-slate-500">
        <p>
          Sources consultées :{" "}
          {v.sources_consultees.map((u, i) => {
            const lien = lienSur(u);
            return (
              <span key={u}>
                {i > 0 && ", "}
                {lien ? (
                  <a href={lien} target="_blank" rel="noopener noreferrer" className="underline hover:text-slate-300">
                    {new URL(lien).hostname}
                  </a>
                ) : (
                  u
                )}
              </span>
            );
          })}
          . Les sites des organisateurs ne sont pas visités automatiquement.
        </p>
        <p>
          Vérifié le {formaterDate(v.date)} (règles v{v.version_regles}). Score calculé automatiquement : une aide à
          la décision, pas une garantie.
        </p>
      </div>
    </section>
  );
}

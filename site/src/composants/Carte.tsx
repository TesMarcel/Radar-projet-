import { LIBELLES_ECHEANCE, prochaineEcheance } from "../lib/filtres";
import { delai, formaterPeriode, lieuLisible } from "../lib/format";
import type { Opportunite } from "../lib/types";
import { BadgeFormat, BadgeStatut, BadgeType } from "./Badges";
import { BoutonFavori } from "./BoutonFavori";
import { couleurScore } from "./Rapport";
import type { Classement } from "../lib/classement";

interface Props {
  opportunite: Opportunite;
  favori: boolean;
  maintenant: Date;
  classement: Classement | null;
  onOuvrir: () => void;
  onFavori: () => void;
}

export function Carte({ opportunite: o, favori, maintenant, classement, onOuvrir, onFavori }: Props) {
  const echeance = prochaineEcheance(o, maintenant);
  const bientot = echeance && delai(echeance.iso, maintenant, o.dates_approximatives ? "UTC" : undefined);
  const lieu = lieuLisible(o);
  return (
    <article className="group relative flex h-full min-w-0 flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4 transition hover:border-emerald-500/50 hover:bg-slate-900">
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          <BadgeType type={o.type} />
          <BadgeFormat format={o.format} />
          {o.statut !== "a_verifier" && <BadgeStatut statut={o.statut} />}
          {classement && (
            <span
              title={classement.compat.recommandation}
              className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${
                classement.compat.accessible
                  ? "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30"
                  : "bg-slate-700/30 text-slate-400 ring-slate-600/40"
              }`}
            >
              {classement.compat.accessible ? `Pour toi : ${classement.note}/100` : "Pas accessible pour toi"}
            </span>
          )}
        </div>
        <BoutonFavori actif={favori} onClick={onFavori} titre={o.titre} />
      </div>

      <h3 className="text-base font-semibold leading-snug break-words text-slate-50">
        {/* Le bouton couvre toute la carte : elle est entièrement cliquable et accessible au clavier. */}
        <button type="button" onClick={onOuvrir} className="text-left after:absolute after:inset-0 focus:outline-none focus-visible:after:rounded-xl focus-visible:after:ring-2 focus-visible:after:ring-emerald-400">
          {o.titre}
        </button>
      </h3>

      <dl className="mt-auto min-w-0 space-y-1 text-sm text-slate-400">
        <div className="flex gap-2">
          <dt className="sr-only">Dates</dt>
          <dd>📅 {formaterPeriode(o)}</dd>
        </div>
        {echeance && bientot && (
          <div>
            <dt className="sr-only">Prochaine échéance</dt>
            <dd className={echeance.quoi === "debut" ? "text-emerald-300" : "text-amber-300"}>
              {LIBELLES_ECHEANCE[echeance.quoi]} {bientot}
            </dd>
          </div>
        )}
        {lieu && (
          <div>
            <dt className="sr-only">Lieu</dt>
            <dd className="truncate">📍 {lieu}</dd>
          </div>
        )}
        {o.eligibilite && (
          <div>
            <dt className="sr-only">Conditions</dt>
            <dd>👥 {o.eligibilite}</dd>
          </div>
        )}
        {o.verification && (
          <div className="flex items-center gap-2 pt-1">
            <dt className="text-xs text-slate-500">Confiance</dt>
            <dd className="flex flex-1 items-center gap-2">
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                <span
                  className={`block h-full ${couleurScore(o.verification.score)}`}
                  style={{ width: `${o.verification.score}%` }}
                />
              </span>
              <span className="text-xs tabular-nums text-slate-400">{o.verification.score}/100</span>
            </dd>
          </div>
        )}
      </dl>
    </article>
  );
}

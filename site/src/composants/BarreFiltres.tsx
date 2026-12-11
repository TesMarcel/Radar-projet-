import type { Dispatch, SetStateAction } from "react";
import { FILTRES_PAR_DEFAUT, type Filtres } from "../lib/filtres";
import { LIBELLES_FORMAT, LIBELLES_TYPE } from "../lib/format";

interface Props {
  filtres: Filtres;
  setFiltres: Dispatch<SetStateAction<Filtres>>;
  nombre: number;
  personnalise: boolean; // profil rempli : options « Pour moi » disponibles
}

const champ =
  "rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500";

export function BarreFiltres({ filtres, setFiltres, nombre, personnalise }: Props) {
  const maj = <K extends keyof Filtres>(cle: K, valeur: Filtres[K]) => setFiltres((f) => ({ ...f, [cle]: valeur }));
  const modifies = JSON.stringify(filtres) !== JSON.stringify(FILTRES_PAR_DEFAUT);

  return (
    <section aria-label="Filtres" className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="flex-1">
          <span className="sr-only">Rechercher</span>
          <input
            type="search"
            value={filtres.texte}
            onChange={(e) => maj("texte", e.target.value)}
            placeholder="Rechercher : titre, organisateur, lieu…"
            className={`${champ} w-full`}
          />
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-400">
          Trier par
          <select value={filtres.tri} onChange={(e) => maj("tri", e.target.value as Filtres["tri"])} className={champ}>
            <option value="date">Prochaine échéance</option>
            <option value="recentes">Plus récemment détectées</option>
            {personnalise && <option value="pour_moi">Pour moi (classement personnalisé)</option>}
          </select>
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <label>
          <span className="sr-only">Type</span>
          <select value={filtres.type} onChange={(e) => maj("type", e.target.value as Filtres["type"])} className={champ}>
            <option value="tous">Tous les types</option>
            {Object.entries(LIBELLES_TYPE).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Format</span>
          <select
            value={filtres.format}
            onChange={(e) => maj("format", e.target.value as Filtres["format"])}
            className={champ}
          >
            <option value="tous">Tous les formats</option>
            {Object.entries(LIBELLES_FORMAT).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Statut</span>
          <select
            value={filtres.statut}
            onChange={(e) => maj("statut", e.target.value as Filtres["statut"])}
            className={champ}
          >
            <option value="actives">À venir et en cours</option>
            <option value="verifiees">Vérifiées seulement</option>
            <option value="suspectes">Suspectes</option>
            <option value="expirees">Expirées</option>
            <option value="toutes">Toutes</option>
          </select>
        </label>
        <button
          type="button"
          aria-pressed={filtres.sauvegardees}
          onClick={() => maj("sauvegardees", !filtres.sauvegardees)}
          className={`${champ} ${filtres.sauvegardees ? "border-amber-400/60 text-amber-300" : ""}`}
        >
          ★ Sauvegardées
        </button>
        {personnalise && (
          <button
            type="button"
            aria-pressed={filtres.compatibles}
            onClick={() => maj("compatibles", !filtres.compatibles)}
            className={`${champ} ${filtres.compatibles ? "border-emerald-400/60 text-emerald-300" : ""}`}
          >
            ✓ Accessibles pour moi
          </button>
        )}
        {modifies && (
          <button
            type="button"
            onClick={() => setFiltres(FILTRES_PAR_DEFAUT)}
            className="px-2 text-sm text-slate-400 underline-offset-2 hover:text-slate-200 hover:underline"
          >
            Réinitialiser
          </button>
        )}
        <p className="ml-auto text-sm text-slate-400" aria-live="polite">
          {nombre} résultat{nombre > 1 ? "s" : ""}
        </p>
      </div>
    </section>
  );
}

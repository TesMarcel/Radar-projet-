import { LIBELLES_FORMAT, LIBELLES_STATUT, LIBELLES_TYPE } from "../lib/format";
import type { FormatOpportunite, Statut, TypeOpportunite } from "../lib/types";

const base = "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset";

const COULEURS_STATUT: Record<Statut, string> = {
  verifie: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/30",
  a_verifier: "bg-slate-500/10 text-slate-300 ring-slate-500/30",
  informations_insuffisantes: "bg-amber-500/10 text-amber-300 ring-amber-500/30",
  suspect: "bg-red-500/10 text-red-300 ring-red-500/40",
  expire: "bg-slate-700/30 text-slate-400 ring-slate-600/40",
  annule: "bg-slate-700/30 text-slate-400 ring-slate-600/40",
};

export function BadgeType({ type }: { type: TypeOpportunite }) {
  return <span className={`${base} bg-cyan-500/10 text-cyan-300 ring-cyan-500/30`}>{LIBELLES_TYPE[type]}</span>;
}

export function BadgeFormat({ format }: { format: FormatOpportunite }) {
  const couleur =
    format === "en_ligne"
      ? "bg-violet-500/10 text-violet-300 ring-violet-500/30"
      : "bg-orange-500/10 text-orange-300 ring-orange-500/30";
  return <span className={`${base} ${couleur}`}>{LIBELLES_FORMAT[format]}</span>;
}

export function BadgeStatut({ statut }: { statut: Statut }) {
  return <span className={`${base} ${COULEURS_STATUT[statut]}`}>{LIBELLES_STATUT[statut]}</span>;
}

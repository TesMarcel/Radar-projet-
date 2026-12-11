import { type ReactNode, useEffect, useRef } from "react";
import { dateDe, formaterDate, LIBELLES_STATUT, lieuLisible, lienSur } from "../lib/format";
import { cle, type Opportunite } from "../lib/types";
import { BadgeFormat, BadgeStatut, BadgeType } from "./Badges";
import { BoutonFavori } from "./BoutonFavori";
import { Rapport } from "./Rapport";
import { SectionCompatibilite } from "./SectionCompatibilite";
import type { Classement } from "../lib/classement";

interface Props {
  opportunite: Opportunite;
  doublons: Opportunite[];
  favori: boolean;
  classement: Classement | null;
  onOuvrirProfil: () => void;
  onFavori: () => void;
  onFermer: () => void;
}

function Ligne({ libelle, valeur }: { libelle: string; valeur: string | null | undefined }) {
  if (!valeur) return null;
  return (
    <div className="grid grid-cols-1 gap-1 py-2.5 sm:grid-cols-3 sm:gap-4">
      <dt className="text-sm text-slate-400">{libelle}</dt>
      <dd className="whitespace-pre-line text-sm text-slate-100 sm:col-span-2">{valeur}</dd>
    </div>
  );
}

function Lien({ href, children }: { href: string | null; children: ReactNode }) {
  const sur = lienSur(href);
  if (!sur) return null;
  return (
    <a
      href={sur}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1 rounded-lg bg-emerald-500/15 px-3 py-2 text-sm font-medium text-emerald-300 ring-1 ring-emerald-500/30 hover:bg-emerald-500/25 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
    >
      {children} ↗
    </a>
  );
}

export function Fiche({ opportunite: o, doublons, favori, classement, onOuvrirProfil, onFavori, onFermer }: Props) {
  const fermer = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    fermer.current?.focus();
    const surTouche = (e: KeyboardEvent) => e.key === "Escape" && onFermer();
    document.addEventListener("keydown", surTouche);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", surTouche);
      document.body.style.overflow = "";
    };
  }, [onFermer]);

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-labelledby="fiche-titre">
      <div className="absolute inset-0 bg-slate-950/70 backdrop-blur-sm" onClick={onFermer} aria-hidden="true" />
      <div className="relative flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-slate-800 bg-slate-900 shadow-2xl">
        <header className="sticky top-0 flex items-start justify-between gap-3 border-b border-slate-800 bg-slate-900/95 p-5 backdrop-blur">
          <div className="space-y-2">
            <div className="flex flex-wrap gap-1.5">
              <BadgeType type={o.type} />
              <BadgeFormat format={o.format} />
              <BadgeStatut statut={o.statut} />
            </div>
            <h2 id="fiche-titre" className="text-xl font-semibold text-slate-50">
              {o.titre}
            </h2>
          </div>
          <div className="flex shrink-0 items-center gap-1">
            <BoutonFavori actif={favori} onClick={onFavori} titre={o.titre} />
            <button
              ref={fermer}
              type="button"
              onClick={onFermer}
              aria-label="Fermer la fiche"
              className="rounded-lg p-1.5 text-xl leading-none text-slate-400 hover:bg-slate-800 hover:text-slate-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
            >
              ✕
            </button>
          </div>
        </header>

        <div className="space-y-6 p-5">
          <div className="flex flex-wrap gap-2">
            <Lien href={o.url}>Voir l'annonce</Lien>
            <Lien href={o.url_officielle}>Site officiel</Lien>
          </div>

          <dl className="divide-y divide-slate-800">
            <Ligne libelle="Début" valeur={o.date_debut ? dateDe(o, o.date_debut) : null} />
            <Ligne libelle="Fin" valeur={o.date_fin ? dateDe(o, o.date_fin) : null} />
            <Ligne
              libelle="Fin des inscriptions"
              valeur={o.date_limite_inscription ? dateDe(o, o.date_limite_inscription) : null}
            />
            {o.dates_approximatives && (
              <p className="py-2 text-xs text-slate-500">
                La source ne précise pas les heures : vérifie l'heure limite exacte sur l'annonce.
              </p>
            )}
            <Ligne libelle="Lieu" valeur={lieuLisible(o)} />
            <Ligne libelle="Organisateur" valeur={o.organisateur} />
            <Ligne libelle="Conditions" valeur={o.eligibilite} />
            <Ligne libelle="Récompenses" valeur={o.recompenses} />
            <Ligne libelle="Frais de participation" valeur={o.frais_participation} />
            <Ligne libelle="Description" valeur={o.description} />
            <Ligne libelle="Statut" valeur={LIBELLES_STATUT[o.statut]} />
            <Ligne libelle="Source" valeur={o.source} />
            <Ligne libelle="Détectée le" valeur={formaterDate(o.premiere_detection)} />
            <Ligne libelle="Mise à jour le" valeur={formaterDate(o.derniere_mise_a_jour)} />
          </dl>

          <SectionCompatibilite classement={classement} onOuvrirProfil={onOuvrirProfil} />

          <Rapport verification={o.verification} />

          {doublons.length > 0 && (
            <section>
              <h3 className="mb-2 text-sm font-semibold text-slate-300">Aussi annoncée sur</h3>
              <ul className="space-y-1 text-sm">
                {doublons.map((d) => (
                  <li key={cle(d)}>
                    <Lien href={d.url}>{d.source}</Lien>
                  </li>
                ))}
              </ul>
            </section>
          )}

          <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-sm text-amber-200">
            ⚠️ Vérifie toujours les informations sur le site officiel avant de t'inscrire. Ne paie jamais de
            frais sans avoir confirmé l'organisateur.
          </p>
        </div>
      </div>
    </div>
  );
}

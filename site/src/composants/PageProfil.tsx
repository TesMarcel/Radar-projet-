import { type ReactNode, useState } from "react";
import { LIBELLES_CRITERE, type Critere } from "../lib/classement";
import { LIBELLES_TYPE } from "../lib/format";
import { decouper, type Deplacement, type Niveau, type Profil, type StatutEtudiant } from "../lib/profil";
import type { TypeOpportunite } from "../lib/types";

interface Props {
  profil: Profil;
  onChange: (profil: Profil) => void;
}

const champ =
  "w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500";
const POIDS = ["Ignoré", "Peu important", "Important", "Très important"];

function Bloc({ titre, aide, children }: { titre: string; aide?: string; children: ReactNode }) {
  return (
    <fieldset className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
      <legend className="px-1 text-base font-semibold text-slate-50">{titre}</legend>
      {aide && <p className="text-sm text-slate-400">{aide}</p>}
      {children}
    </fieldset>
  );
}

function ListeTexte({ libelle, valeurs, exemple, onChange }: {
  libelle: string;
  valeurs: string[];
  exemple: string;
  onChange: (v: string[]) => void;
}) {
  // Texte libre tant que l'on tape, découpé en éléments à la sortie du champ.
  const [texte, setTexte] = useState(valeurs.join(", "));
  return (
    <label className="block space-y-1">
      <span className="text-sm text-slate-300">{libelle}</span>
      <input
        className={champ}
        value={texte}
        placeholder={exemple}
        onChange={(e) => setTexte(e.target.value)}
        onBlur={() => onChange(decouper(texte))}
      />
      {valeurs.length > 0 && (
        <span className="flex flex-wrap gap-1.5 pt-1">
          {valeurs.map((v) => (
            <span key={v} className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-xs text-emerald-300 ring-1 ring-emerald-500/30">
              {v}
            </span>
          ))}
        </span>
      )}
    </label>
  );
}

export function PageProfil({ profil, onChange }: Props) {
  const maj = <K extends keyof Profil>(cle: K, valeur: Profil[K]) => onChange({ ...profil, [cle]: valeur });
  const basculerDomaine = (t: TypeOpportunite) =>
    maj("domaines", profil.domaines.includes(t) ? profil.domaines.filter((d) => d !== t) : [...profil.domaines, t]);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-100">
        🔒 Ton profil est enregistré <strong>uniquement dans ce navigateur</strong>. Il n'est jamais envoyé en ligne
        ni publié dans le dépôt. Sur un autre appareil, il faudra le remplir à nouveau.
      </div>

      <Bloc titre="Mes compétences" aide="Langages, frameworks et outils que tu sais utiliser, séparés par des virgules.">
        <ListeTexte
          libelle="Compétences"
          valeurs={profil.competences}
          exemple="Python, JavaScript, React, Linux, SQL, Figma…"
          onChange={(v) => maj("competences", v)}
        />
        <label className="block space-y-1">
          <span className="text-sm text-slate-300">Niveau technique</span>
          <select className={champ} value={profil.niveau} onChange={(e) => maj("niveau", e.target.value as Niveau)}>
            <option value="debutant">Débutant (premiers projets, premiers hackathons)</option>
            <option value="intermediaire">Intermédiaire (quelques projets menés)</option>
            <option value="avance">Avancé (expérience solide, compétitions déjà faites)</option>
          </select>
        </label>
        <label className="block space-y-1">
          <span className="text-sm text-slate-300">Je suis</span>
          <select className={champ} value={profil.statut} onChange={(e) => maj("statut", e.target.value as StatutEtudiant)}>
            <option value="etudiant">Étudiant(e) à l'université ou en école</option>
            <option value="lyceen">Lycéen(ne)</option>
            <option value="autre">Ni l'un ni l'autre (professionnel, autre)</option>
          </select>
        </label>
      </Bloc>

      <Bloc titre="Domaines préférés">
        <div className="flex flex-wrap gap-2">
          {(Object.entries(LIBELLES_TYPE) as Array<[TypeOpportunite, string]>).map(([t, libelle]) => {
            const actif = profil.domaines.includes(t);
            return (
              <button
                key={t}
                type="button"
                aria-pressed={actif}
                onClick={() => basculerDomaine(t)}
                className={`rounded-full px-3 py-1.5 text-sm ring-1 transition focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                  actif ? "bg-emerald-500/15 text-emerald-300 ring-emerald-500/40" : "text-slate-400 ring-slate-700 hover:text-slate-200"
                }`}
              >
                {libelle}
              </button>
            );
          })}
        </div>
      </Bloc>

      <Bloc titre="Où puis-je participer ?">
        <div className="space-y-2 text-sm text-slate-200">
          {(
            [
              ["en_ligne", "Uniquement en ligne"],
              ["pays", "En ligne, et en présentiel dans certains pays"],
              ["partout", "Partout (je peux voyager)"],
            ] as Array<[Deplacement, string]>
          ).map(([v, libelle]) => (
            <label key={v} className="flex items-center gap-2">
              <input
                type="radio"
                name="deplacement"
                checked={profil.deplacement === v}
                onChange={() => maj("deplacement", v)}
                className="accent-emerald-500"
              />
              {libelle}
            </label>
          ))}
        </div>
        {profil.deplacement === "pays" && (
          <ListeTexte
            libelle="Pays où je peux me rendre"
            valeurs={profil.pays}
            exemple="Cameroun, Nigeria, France…"
            onChange={(v) => maj("pays", v)}
          />
        )}
      </Bloc>

      <Bloc
        titre="Mes priorités pour le classement « Pour moi »"
        aide="Ce qui compte le plus pour toi quand le radar classe les opportunités."
      >
        <div className="space-y-4">
          {(Object.keys(LIBELLES_CRITERE) as Critere[]).map((c) => (
            <label key={c} className="block space-y-1">
              <span className="flex justify-between text-sm text-slate-300">
                {LIBELLES_CRITERE[c]}
                <span className="text-slate-400">{POIDS[profil.priorites[c]]}</span>
              </span>
              <input
                type="range"
                min={0}
                max={3}
                step={1}
                value={profil.priorites[c]}
                onChange={(e) => maj("priorites", { ...profil.priorites, [c]: Number(e.target.value) })}
                className="w-full accent-emerald-500"
              />
            </label>
          ))}
        </div>
      </Bloc>

      <p className="text-center text-xs text-slate-500">
        Les modifications sont enregistrées automatiquement. La compatibilité mesure l'adéquation technique, pas tes
        chances de gagner.
      </p>
    </div>
  );
}

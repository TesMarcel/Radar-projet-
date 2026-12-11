import { useCallback, useEffect, useMemo, useState } from "react";
import { BarreFiltres } from "./composants/BarreFiltres";
import { Calendrier } from "./composants/Calendrier";
import { Carte } from "./composants/Carte";
import { Fiche } from "./composants/Fiche";
import { PageProfil } from "./composants/PageProfil";
import { classer, type Classement } from "./lib/classement";
import { chargerDonnees } from "./lib/donnees";
import { basculer, ecrireFavoris, lireFavoris } from "./lib/favoris";
import { doublonsDe, FILTRES_PAR_DEFAUT, filtrer, statistiques, type Filtres } from "./lib/filtres";
import { formaterDate } from "./lib/format";
import { ecrireProfil, lireProfil, profilRempli, type Profil } from "./lib/profil";
import { cle, type Opportunite } from "./lib/types";

type Vue = "liste" | "calendrier" | "profil";

const ONGLETS: Array<[Vue, string]> = [
  ["liste", "Liste"],
  ["calendrier", "Calendrier"],
  ["profil", "Mon profil"],
];
type Etat = { type: "chargement" } | { type: "erreur"; message: string } | { type: "pret"; liste: Opportunite[] };

function Tuile({ valeur, libelle }: { valeur: number; libelle: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <p className="text-3xl font-semibold tabular-nums text-slate-50">{valeur}</p>
      <p className="mt-1 text-sm text-slate-400">{libelle}</p>
    </div>
  );
}

export default function App() {
  const [etat, setEtat] = useState<Etat>({ type: "chargement" });
  const [filtres, setFiltres] = useState<Filtres>(FILTRES_PAR_DEFAUT);
  const [vue, setVue] = useState<Vue>("liste");
  const [favoris, setFavoris] = useState<Set<string>>(() => lireFavoris());
  const [ouverte, setOuverte] = useState<Opportunite | null>(null);
  const [profil, setProfil] = useState<Profil>(() => lireProfil());
  const maintenant = useMemo(() => new Date(), []);

  useEffect(() => {
    const controle = new AbortController();
    chargerDonnees(controle.signal)
      .then((liste) => setEtat({ type: "pret", liste }))
      .catch((e: unknown) => {
        if (!controle.signal.aborted) setEtat({ type: "erreur", message: e instanceof Error ? e.message : String(e) });
      });
    return () => controle.abort();
  }, []);

  useEffect(() => ecrireFavoris(favoris), [favoris]);
  useEffect(() => ecrireProfil(profil), [profil]);

  const liste = etat.type === "pret" ? etat.liste : [];
  const personnalise = profilRempli(profil);
  // Classement personnalisé (M11), calculé dans le navigateur à partir du profil local.
  const classements = useMemo(() => {
    const m = new Map<string, Classement>();
    if (personnalise) for (const c of classer(profil, liste, maintenant)) m.set(cle(c.opportunite), c);
    return m;
  }, [personnalise, profil, liste, maintenant]);
  const resultats = useMemo(() => {
    let r = filtrer(liste, filtres, favoris, maintenant);
    if (personnalise && filtres.compatibles) r = r.filter((o) => classements.get(cle(o))?.compat.accessible);
    if (personnalise && filtres.tri === "pour_moi")
    {
      // Même ordre que le classement (et donc que le bandeau « Les meilleures pour toi »).
      const rang = new Map([...classements.keys()].map((k, i) => [k, i]));
      r = [...r].sort((a, b) => (rang.get(cle(a)) ?? 0) - (rang.get(cle(b)) ?? 0));
    }
    return r;
  }, [liste, filtres, favoris, maintenant, personnalise, classements]);
  const meilleures = useMemo(
    () =>
      [...classements.values()]
        .filter((c) => c.compat.accessible && c.opportunite.doublon_de === null &&
          !["expire", "annule", "suspect"].includes(c.opportunite.statut))
        .slice(0, 3),
    [classements],
  );
  const stats = useMemo(() => statistiques(liste, maintenant), [liste, maintenant]);
  const derniereMaj = useMemo(
    () => liste.reduce<string | null>((max, o) => (!max || o.derniere_mise_a_jour > max ? o.derniere_mise_a_jour : max), null),
    [liste],
  );
  const fermer = useCallback(() => setOuverte(null), []);
  const basculerFavori = (o: Opportunite) => setFavoris((f) => basculer(f, cle(o)));

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div className="flex items-center gap-3">
          <img src="./icone.svg" alt="" className="h-10 w-10" />
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-50">Hackathon Radar</h1>
            <p className="text-sm text-slate-400">
              {derniereMaj ? `Dernière mise à jour : ${formaterDate(derniereMaj)}` : "Veille personnelle d'opportunités tech"}
            </p>
          </div>
        </div>
        <nav aria-label="Vues" className="flex rounded-lg border border-slate-800 bg-slate-900 p-1">
          {ONGLETS.map(([v, libelle]) => (
            <button
              key={v}
              type="button"
              onClick={() => setVue(v)}
              aria-current={vue === v ? "page" : undefined}
              className={`rounded-md px-4 py-1.5 text-sm font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
                vue === v ? "bg-emerald-500/15 text-emerald-300" : "text-slate-400 hover:text-slate-100"
              }`}
            >
              {libelle}
            </button>
          ))}
        </nav>
      </header>

      {etat.type === "chargement" && <p className="py-12 text-center text-slate-400">Chargement…</p>}

      {etat.type === "erreur" && (
        <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-red-200">
          Impossible d'afficher les données : {etat.message}
        </p>
      )}

      {etat.type === "pret" && (
        <main className="space-y-6">
          <section aria-label="Chiffres clés" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Tuile valeur={stats.actives} libelle="À venir ou en cours" />
            <Tuile valeur={stats.nouvelles7j} libelle="Nouvelles cette semaine" />
            <Tuile valeur={stats.echeances7j} libelle="Échéances sous 7 jours" />
            <Tuile valeur={stats.enLigne} libelle="En ligne" />
          </section>

          {vue === "liste" ? (
            <>
              {meilleures.length > 0 && (
                <section aria-labelledby="pour-toi" className="space-y-2">
                  <h2 id="pour-toi" className="text-sm font-semibold text-emerald-300">
                    ⭐ Les meilleures pour toi
                  </h2>
                  <ol className="grid gap-3 md:grid-cols-3">
                    {meilleures.map((c, i) => (
                      <li key={cle(c.opportunite)}>
                        <button
                          type="button"
                          onClick={() => setOuverte(c.opportunite)}
                          className="flex h-full w-full flex-col gap-1 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 text-left transition hover:border-emerald-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                        >
                          <span className="text-xs text-emerald-300">
                            n°{i + 1} · {c.note}/100
                          </span>
                          <span className="font-medium text-slate-50">{c.opportunite.titre}</span>
                          <span className="text-xs text-slate-400">{c.compat.recommandation}</span>
                        </button>
                      </li>
                    ))}
                  </ol>
                </section>
              )}
              <BarreFiltres
                filtres={filtres}
                setFiltres={setFiltres}
                nombre={resultats.length}
                personnalise={personnalise}
              />
              {resultats.length === 0 ? (
                <p className="py-12 text-center text-slate-400">Aucune opportunité ne correspond à ces filtres.</p>
              ) : (
                <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                  {resultats.map((o) => (
                    <li key={cle(o)} className="flex min-w-0">
                      <div className="w-full min-w-0">
                        <Carte
                          opportunite={o}
                          favori={favoris.has(cle(o))}
                          maintenant={maintenant}
                          classement={classements.get(cle(o)) ?? null}
                          onOuvrir={() => setOuverte(o)}
                          onFavori={() => basculerFavori(o)}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </>
          ) : vue === "calendrier" ? (
            <Calendrier opportunites={liste} maintenant={maintenant} favoris={favoris} onOuvrir={setOuverte} />
          ) : (
            <PageProfil profil={profil} onChange={setProfil} />
          )}
        </main>
      )}

      <footer className="mt-12 border-t border-slate-800 pt-6 text-center text-xs text-slate-500">
        Données collectées automatiquement depuis des sources publiques (CTFtime, Devpost, MLH, Zindi). Vérifie toujours le site
        officiel. Les sauvegardes ★ restent dans ce navigateur.
      </footer>

      {ouverte && (
        <Fiche
          opportunite={ouverte}
          doublons={doublonsDe(liste, ouverte)}
          favori={favoris.has(cle(ouverte))}
          classement={classements.get(cle(ouverte)) ?? null}
          onOuvrirProfil={() => {
            setOuverte(null);
            setVue("profil");
          }}
          onFavori={() => basculerFavori(ouverte)}
          onFermer={fermer}
        />
      )}
    </div>
  );
}

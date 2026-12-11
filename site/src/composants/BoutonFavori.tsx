interface Props {
  actif: boolean;
  titre: string;
  onClick: () => void;
}

export function BoutonFavori({ actif, titre, onClick }: Props) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={actif}
      aria-label={actif ? `Retirer « ${titre} » des sauvegardes` : `Sauvegarder « ${titre} »`}
      title={actif ? "Retirer des sauvegardes" : "Sauvegarder"}
      className={`relative z-10 rounded-lg p-1.5 text-lg leading-none transition hover:bg-slate-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400 ${
        actif ? "text-amber-300" : "text-slate-500 hover:text-slate-300"
      }`}
    >
      {actif ? "★" : "☆"}
    </button>
  );
}

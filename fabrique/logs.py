import sys
from datetime import datetime


class FournisseurError(Exception):
    """Erreur lors d'un appel à un fournisseur externe (script, voix ou images)."""

    def __init__(self, fournisseur: str, etape: str, detail: str | None = None):
        self.fournisseur = fournisseur
        self.etape = etape
        self.detail = detail
        super().__init__(f"{fournisseur} — {etape}")


def log_etape(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")


def log_erreur(exc: FournisseurError) -> None:
    print(
        f"Erreur — fournisseur « {exc.fournisseur} » pendant l'étape « {exc.etape} ». "
        "Production arrêtée, aucun appel supplémentaire n'a été effectué.",
        file=sys.stderr,
    )

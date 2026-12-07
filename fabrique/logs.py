import sys
from datetime import datetime

from fabrique import config

_MESSAGES_CATEGORIE = {
    "cle_invalide": "clé d'accès invalide, manquante ou refusée par le fournisseur",
    "quota_epuise": "quota ou solde épuisé auprès du fournisseur",
    "transitoire": "panne ou indisponibilité temporaire du fournisseur (nouvelles tentatives épuisées)",
    "autre": "erreur inattendue",
}


def rediger_cle(texte: str) -> str:
    """Retire toute valeur de clé API connue d'un texte d'erreur (PLAN Phase 6) — y
    compris quand elle apparaît dans l'URL d'une requête (ex. Google TTS, clé passée en
    paramètre de requête plutôt qu'en en-tête) : aucune clé ne doit jamais apparaître
    dans un message affiché ou journalisé. OPENAI_API_KEY (PLAN Phase 7) suit la même
    règle : toute nouvelle clé de fournisseur doit être ajoutée ici."""
    for cle in (config.ANTHROPIC_API_KEY, config.GOOGLE_TTS_API_KEY, config.FAL_KEY, config.OPENAI_API_KEY):
        if cle:
            texte = texte.replace(cle, "***")
    return texte


class FournisseurError(Exception):
    """Erreur lors d'un appel à un fournisseur externe (script, voix ou images).
    categorie (PLAN Phase 6, P6-C5) : "transitoire" (réseau, 429, 5xx), "cle_invalide"
    (401/403 ou clé absente), "quota_epuise" (402), "autre" (défaut)."""

    def __init__(self, fournisseur: str, etape: str, detail: str | None = None, categorie: str = "autre"):
        self.fournisseur = fournisseur
        self.etape = etape
        self.detail = rediger_cle(detail) if detail else detail
        self.categorie = categorie
        super().__init__(f"{fournisseur} — {etape}")


def log_etape(message: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")


def log_erreur(exc: FournisseurError) -> None:
    # Message catégorisé uniquement — jamais exc.detail (qui peut dériver du texte brut
    # d'une exception fournisseur) affiché tel quel, même redigé : ceinture et bretelles
    # contre toute fuite de clé (PLAN Phase 6).
    message = _MESSAGES_CATEGORIE.get(exc.categorie, _MESSAGES_CATEGORIE["autre"])
    print(
        f"Erreur — fournisseur « {exc.fournisseur} » pendant l'étape « {exc.etape} » : {message}. "
        "Production arrêtée, aucun appel supplémentaire n'a été effectué. Le dossier de travail "
        "reste utilisable pour une reprise.",
        file=sys.stderr,
    )

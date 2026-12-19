"""Langue de la requête (fr par défaut, en sur demande) : t(fr, en) choisit le texte. Les valeurs des données sources restent en français."""
import contextvars

_lang = contextvars.ContextVar("lang", default="fr")


def set_lang(v):
    _lang.set("en" if str(v or "").lower().startswith("en") else "fr")


def est_en():
    return _lang.get() == "en"


def t(fr, en):
    return en if est_en() else fr

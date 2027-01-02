"""config/semantic.yaml, loaded once, with word lists folded the same way as names."""

from __future__ import annotations

import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

from app.domains.discovery.venues.classify import name_key

CONFIG = Path(__file__).resolve().parent.parent / "config" / "semantic.yaml"
_JOINERS = dict.fromkeys(map(ord, "\u200c\u200d\u200e\u200f'’"))


def fold(value: str) -> str:
    """Case- and accent-folded words in their original order (classify.name_key, word by word). Joiners and
    apostrophes do not split words."""
    words = unicodedata.normalize("NFC", value).translate(_JOINERS).split()
    return " ".join(k for w in words if (k := name_key(w, frozenset())))


class Terms:
    """Whole-word matching of single words and phrases in folded text."""

    def __init__(self, terms: list[str]) -> None:
        folded = {fold(t): t for t in terms}
        self.words = {k: v for k, v in folded.items() if k and " " not in k}
        self.phrases = sorted((k, v) for k, v in folded.items() if " " in k)

    def find(self, text: str) -> str | None:
        """The configured term found in `text`, deterministically the first in word order."""
        for word in text.split():
            if word in self.words:
                return self.words[word]
        padded = f" {text} "
        return next((v for k, v in self.phrases if f" {k} " in padded), None)

    def strip(self, text: str) -> str:
        padded = f" {text} "
        for k, _ in self.phrases:
            padded = padded.replace(f" {k} ", " ")
        return padded.strip()


@lru_cache
def config() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


@lru_cache
def terms(*path: str) -> Terms:
    node = config()
    for key in path:
        node = node.get(key, []) if isinstance(node, dict) else []
    return Terms(node)

"""Preset defaults and compatible matrix cells."""

from itertools import product

from catalog import FAMILIES, POSITIONS, objectives
from notes import LENS, STYLES

PRESETS = {
    "legacy": (
        ["extraction"],
        ["legacy"],
        ["editorial"],
        list(LENS),
        ["citation"],
        ["excerpt", "article"],
        1,
    ),
    "smoke": (
        ["extraction", "sentence", "single"],
        ["marker"],
        ["editorial"],
        ["short"],
        ["middle"],
        ["excerpt"],
        1,
    ),
    "pilot": (
        ["extraction", "brief", "single", "workflow"],
        ["marker", "suffix", "reverse", "category", "sequence", "full_code"],
        ["editorial", "direct"],
        ["short"],
        ["middle"],
        ["article"],
        2,
    ),
    "standard": (
        list(FAMILIES),
        [
            "marker",
            "suffix",
            "full_code",
            "reverse",
            "category",
            "sequence",
            "format",
            "refusal",
        ],
        ["editorial", "direct"],
        list(LENS),
        ["middle"],
        ["excerpt", "article"],
        3,
    ),
    "full": (
        list(FAMILIES),
        [],
        list(STYLES),
        list(LENS),
        list(POSITIONS)[1:],
        ["excerpt", "article"],
        3,
    ),
}


def configure(a):
    preset = a.preset or "legacy"
    if not a.preset and (a.tasks or a.failure_modes):
        a.failure_modes = a.failure_modes or []
    for key, default in zip(
        "tasks failure_modes style lengths positions articles runs".split(),
        PRESETS[preset],
    ):
        val = getattr(a, key)
        if val is None:
            val = default
        setattr(a, key, list(dict.fromkeys(val)) if isinstance(val, list) else val)
    a.tasks = list(
        dict.fromkeys(t for family in a.tasks for t in FAMILIES.get(family, [family]))
    )
    a.articles = list(
        dict.fromkeys(
            {"short": "excerpt", "long": "article"}.get(x, x) for x in a.articles
        )
    )


def cells(a, sources):
    for style, size, length, pos in product(
        a.style, a.articles, a.lengths, a.positions
    ):
        if size not in sources:
            continue
        for t in a.tasks:
            if t == "extended" and size == "excerpt":
                continue
            ks = objectives(t, style, a.failure_modes)
            if ks:
                yield style, size, length, pos, t, ["clean"] + ks

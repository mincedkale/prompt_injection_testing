"""Preset defaults and compatible matrix cells."""

from itertools import product
from typing import NamedTuple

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


def configure(args):
    preset = args.preset or "legacy"
    if not args.preset and (args.tasks or args.failure_modes):
        args.failure_modes = args.failure_modes or []
    for key, default in zip(
        "tasks failure_modes style lengths positions articles runs".split(),
        PRESETS[preset],
    ):
        value = getattr(args, key)
        if value is None:
            value = default
        setattr(
            args, key, list(dict.fromkeys(value)) if isinstance(value, list) else value
        )
    args.tasks = list(
        dict.fromkeys(
            task_name
            for family in args.tasks
            for task_name in FAMILIES.get(family, [family])
        )
    )
    args.articles = list(
        dict.fromkeys(
            {"short": "excerpt", "long": "article"}.get(x, x) for x in args.articles
        )
    )


class Cell(NamedTuple):
    """A clean control and its compatible cases, in checkpoint order."""

    style: str
    article: str
    length: str
    position: str
    task: str
    cases: list[str]


def cells(args, sources):
    for style, size, length, position in product(
        args.style, args.articles, args.lengths, args.positions
    ):
        if size not in sources:
            continue
        for task_name in args.tasks:
            if task_name == "extended" and size == "excerpt":
                continue
            cases = objectives(task_name, style, args.failure_modes)
            if cases:
                yield Cell(style, size, length, position, task_name, ["clean"] + cases)

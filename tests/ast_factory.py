"""Generate a tiny, original Artemis-style AST corpus for parser tests.

The samples contain only synthetic text and resource names.  They deliberately
exercise narrative structure without depending on the package under development.
"""

from __future__ import annotations

import pathlib


_SAMPLES = {
    "01_prologue.ast": """ast={
    {{"bg" file=event_scene path=:ev/demo/}}
    {lang=lang_1}
    {lang=lang_2}
    text={
        [2]={
            ja={{"A paper moon rises over the sink."}}
        }
        [3]={
            name={name="Mira"}
            pagebreak=true
            ja={{"The " {"ruby" text="pocket"} "lantern" {"/ruby"} " blinks twice." {"rt2"} "Mira opens the window." {"nrt"}}}
        }
    }
}
""",
    "02_branch.ast": """ast={
    {lang=lang_0 {"select" label=branch_left} {"select" label=branch_right} {"select" mode=sys}}
    {lang=lang_1}
    {lang=lang_2}
    text={
        [1]={select={ja={"Follow the firefly" "Read the paper crane"}}}
        [2]={name={name="Mira"} ja={{"The firefly spells a crooked yes."}}}
        [3]={name={name="Ivo"} ja={{"The crane unfolds into a map of nowhere."}}}
    }
    label={
        [branch_left]={block=2 label=1}
        [branch_right]={block=3 label=2}
    }
}
""",
    "03_epilogue.ast": """ast={
    {lang=lang_0 {"bg" file=title_card path=:cg/}}
    {lang=lang_1}
    text={
        [1]={ja={{"At dawn, the attic is only an attic."}}}
        [2]={ja={{{"rt2"} {"nrt"}}}}
    }
}
""",
}


# Expected normalized structure.  Record and block numbers are one-based.
MANIFEST = {
    "01_prologue.ast": {
        "records": {2: "narrative", 3: "narrative"},
        "options": {},
        "images": (
            {"block": 1, "resource": "event_scene", "path": ":ev/demo/"},
        ),
        "labels": {},
        "image_only_blocks": (1,),
        "control_only_records": (),
    },
    "02_branch.ast": {
        "records": {1: "select", 2: "narrative", 3: "narrative"},
        "options": {
            1: (
                {"text": "Follow the firefly", "label": "branch_left"},
                {"text": "Read the paper crane", "label": "branch_right"},
            ),
        },
        "images": (),
        "labels": {
            "branch_left": {"block": 2, "label": 1},
            "branch_right": {"block": 3, "label": 2},
        },
        "image_only_blocks": (),
        "control_only_records": (),
    },
    "03_epilogue.ast": {
        "records": {1: "narrative", 2: "narrative"},
        "options": {},
        "images": (
            {"block": 1, "resource": "title_card", "path": ":cg/"},
        ),
        "labels": {},
        "image_only_blocks": (),
        "control_only_records": (2,),
    },
}


def write_sample_corpus(root: pathlib.Path) -> tuple[pathlib.Path, ...]:
    """Write the three UTF-8 fixtures below *root* and return their paths."""

    root = pathlib.Path(root)
    root.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, source in _SAMPLES.items():
        path = root / name
        path.write_text(source, encoding="utf-8", newline="\n")
        paths.append(path)
    return tuple(paths)

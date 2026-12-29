"""Offline, portable achievement banks and deterministic résumé recipes."""

import json
import os
import re
import stat
from pathlib import Path

from swelist import resume_render, resume_store

DEFAULT_BANK = Path("resume-bank.json")
LIMIT = 256 * 1024
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")
CV_FIELDS = {"name", "email", "location", "phone", "website", "social_networks"}
ENTRY_FIELDS = {
    "company",
    "position",
    "institution",
    "area",
    "degree",
    "name",
    "label",
    "details",
    "location",
    "start_date",
    "end_date",
    "date",
    "summary",
}

STARTER = {
    "schema_version": 1,
    "cv": {"name": "Alex Example", "email": "alex@example.com"},
    "entries": [
        {
            "id": "example-work",
            "section": "experience",
            "entry": {"company": "Example Workshop", "position": "Developer", "start_date": "2024-01", "end_date": "present"},
            "achievements": [
                {
                    "id": "api-reliability",
                    "text": "Built a reliable service for synthetic inventory records.",
                    "tags": ["backend", "python"],
                    "evidence": "Replace with your own verified evidence.",
                },
                {"id": "data-validation", "text": "Added data validation for example records.", "tags": ["data", "python"]},
            ],
        },
        {
            "id": "example-project",
            "section": "projects",
            "entry": {"name": "Example Data Notebook", "date": "2024-03"},
            "achievements": [
                {
                    "id": "project-report",
                    "text": "Created a reproducible report from fictional data.",
                    "tags": ["data", "reporting"],
                },
            ],
        },
        {
            "id": "example-education",
            "section": "education",
            "entry": {"institution": "Example College", "area": "Computer Science", "degree": "BS", "end_date": "2023"},
            "achievements": [],
        },
    ],
    "recipes": {
        "backend": [
            {"entry": "example-work", "achievements": ["api-reliability"]},
            {"entry": "example-education", "achievements": []},
        ],
        "data": [
            {"entry": "example-work", "achievements": ["data-validation"]},
            {"entry": "example-project", "achievements": ["project-report"]},
            {"entry": "example-education", "achievements": []},
        ],
    },
}


def _object(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys() or value.keys() - set(required) - set(optional):
        raise ValueError("Invalid bank fields. See the starter bank schema.")
    return value


def _list(value):
    if not isinstance(value, list):
        raise ValueError("Expected a list in the achievement bank or recipe.")
    return value


def _id(value):
    if not isinstance(value, str) or ID.fullmatch(value) is None:
        raise ValueError("Use stable IDs with letters, numbers, dots, underscores or hyphens (up to 80 characters).")
    return value


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 8192 or "\x00" in value:
        raise ValueError("Use nonempty text up to 8192 characters.")
    return value


def _unique_json(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate JSON key in bank.")
        result[name] = value
    return result


def _constant(_):
    raise ValueError("Non-finite numbers are not supported in the bank.")


def _read(path):
    if path.suffix.lower() != ".json" or path.is_symlink() or not path.is_file():
        raise ValueError("Choose a regular JSON achievement bank file.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("Choose a regular JSON achievement bank file.")
        data = handle.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Achievement bank exceeds 256 KiB.")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_json, parse_constant=_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise ValueError("Invalid UTF-8 JSON achievement bank.") from None


def _entry(raw, seen):
    item = _object(raw, {"id", "section", "entry", "achievements"})
    _id(item["id"])
    _text(item["section"])
    fields = _object(item["entry"], set(), ENTRY_FIELDS)
    if not fields:
        raise ValueError("Each bank entry must contain RenderCV entry fields.")
    for value in fields.values():
        _text(value)
    achievements = {}
    for raw_achievement in _list(item["achievements"]):
        a = _object(raw_achievement, {"id", "text", "tags"}, {"evidence"})
        aid = _id(a["id"])
        _text(a["text"])
        for tag in _list(a["tags"]):
            if not _text(tag).isprintable() or len(tag) > 80:
                raise ValueError("Tags must be printable labels up to 80 characters.")
        if "evidence" in a:
            _text(a["evidence"])
        if aid in seen:
            raise ValueError("Achievement IDs must be globally unique.")
        seen.add(aid)
        achievements[aid] = a
    return item, achievements


def _validate_recipe(recipe, entries):
    selected = set()
    selections = _list(recipe)
    if not selections:
        raise ValueError("Recipes must select at least one bank entry.")
    for selection in selections:
        _object(selection, {"entry", "achievements"})
        eid = _id(selection["entry"])
        if eid not in entries or eid in selected:
            raise ValueError("Recipe has an unknown or repeated entry ID.")
        selected.add(eid)
        _, achievements = entries[eid]
        selected_ids = set()
        for aid in _list(selection["achievements"]):
            _id(aid)
            if aid not in achievements or aid in selected_ids:
                raise ValueError("Recipe has an unknown, repeated or cross-entry achievement ID.")
            selected_ids.add(aid)


def load(path):
    bank = _object(_read(path), {"schema_version", "cv", "entries", "recipes"})
    if type(bank["schema_version"]) is not int or bank["schema_version"] != 1:
        raise ValueError("Unsupported achievement bank schema version.")
    for key, value in _object(bank["cv"], {"name"}, CV_FIELDS - {"name"}).items():
        if key == "social_networks":
            for network in _list(value):
                _object(network, {"network", "username"})
                _text(network["network"])
                _text(network["username"])
        else:
            _text(value)
    entries, seen = {}, set()
    for raw in _list(bank["entries"]):
        entry, achievements = _entry(raw, seen)
        if entry["id"] in entries:
            raise ValueError("Bank entry IDs must be unique.")
        entries[entry["id"]] = (entry, achievements)
    recipes = bank["recipes"]
    if not isinstance(recipes, dict) or not recipes:
        raise ValueError("Define at least one named recipe.")
    for name, recipe in recipes.items():
        _id(name)
        _validate_recipe(recipe, entries)
    return bank, entries


def list_achievements(path, tag=None):
    """Return reusable facts, never the private evidence field."""
    _, entries = load(path)
    for entry, achievements in entries.values():
        for a in achievements.values():
            if tag is None or any(t.casefold() == tag.casefold() for t in a["tags"]):
                yield {"id": a["id"], "entry": entry["id"], "section": entry["section"], "text": a["text"], "tags": a["tags"]}


def _encode(document):
    return (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def initialize(path):
    resume_store.write_new(path, _encode(STARTER), ".json")


def assemble(path, recipe):
    bank, entries = load(path)
    if recipe not in bank["recipes"]:
        raise ValueError("Unknown recipe. See recipe names in the bank.")
    sections = {}
    for selection in bank["recipes"][recipe]:
        entry, achievements = entries[selection["entry"]]
        fields = dict(entry["entry"])
        bullets = [achievements[aid]["text"] for aid in selection["achievements"]]
        if bullets:
            fields["highlights"] = bullets
        sections.setdefault(entry["section"], []).append(fields)
    result = {"cv": dict(bank["cv"], sections=sections)}
    resume_render._check_text(result)
    data = _encode(result)  # JSON is valid YAML. Official schema validation occurs on save.
    if len(data) > resume_render.YAML_LIMIT:
        raise ValueError("Assembled résumé exceeds 256 KiB.")
    return data

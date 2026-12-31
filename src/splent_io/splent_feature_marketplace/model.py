"""The model a feature publishes, feature.uvl, as its page draws it.

The CLI checked it before the release: a tree that starts at the feature,
where each node stands for a value of one of its own settings. Here it only
has to be read, and anything that is not that shape draws nothing.
"""

import re

GROUPS = ("mandatory", "optional", "alternative", "or")
_NODE = re.compile(r"(?:(Boolean|Integer|Real|String)\s+)?(\w+)\s*(?:\{(.*)\})?$")
_ATTRIBUTE = re.compile(r"(\w+)\s+'([^']*)'")
#: What a setting takes when the tree does not list its values.
_KINDS = {"Integer": "number", "Real": "number", "String": "text"}


def feature_model(feature) -> dict | None:
    """``{"root", "uvl", "choices", "rules"}``, None without a model.

    A choice is ``{"name", "setting", "help", "always", "many", "kind",
    "values", "choices"}``: ``values`` are its options, as ``{"value",
    "default"}``, and ``choices`` what hangs from it."""
    text = feature.get("uvl")
    if not isinstance(text, str):
        return None
    root, rules = _read(text)
    if root is None or not root["groups"]:
        return None
    schema = feature.get("schema")
    schema = schema if isinstance(schema, dict) else {}
    return {
        "root": root["name"],
        "uvl": text.strip(),
        "choices": _choices(root, schema, f"{root['name']}_"),
        "rules": rules,
    }


def _read(text: str) -> tuple[dict | None, list[str]]:
    """The tree and the constraints. A node keeps its children by group."""
    root, rules, section, above = None, [], None, []
    for raw in text.splitlines():
        line = raw.partition("//")[0].rstrip()
        word = line.strip()
        if not word:
            continue
        if line == word:
            section, above = word, []
            continue
        if section == "constraints":
            rules.append(word)
        if section != "features":
            continue
        indent = len(line) - len(line.lstrip())
        while above and above[-1][0] >= indent:
            above.pop()
        parent = above[-1][1] if above else None
        if word in GROUPS:
            if parent is None or "groups" not in parent:
                return None, []
            group = {"kind": word, "nodes": []}
            parent["groups"].append(group)
            above.append((indent, group))
            continue
        found = _NODE.match(word)
        if not found or (root is not None and "nodes" not in (parent or {})):
            return None, []
        kind, name, attributes = found.groups()
        node = {
            "name": name,
            "kind": _KINDS.get(kind, ""),
            "attributes": dict(_ATTRIBUTE.findall(attributes or "")),
            "groups": [],
        }
        if root is None:
            root = node
        else:
            parent["nodes"].append(node)
        above.append((indent, node))
    return root, rules


def _choices(node: dict, schema: dict, prefix: str) -> list[dict]:
    return [
        _choice(child, group["kind"], schema, prefix)
        for group in node["groups"]
        for child in group["nodes"]
        if "value" not in child["attributes"]
    ]


def _choice(node: dict, group: str, schema: dict, prefix: str) -> dict:
    key = node["attributes"].get("param", "")
    declared = schema.get(key)
    declared = declared if isinstance(declared, dict) else {}
    default = declared.get("default")
    values, many = [], False
    for options in node["groups"]:
        for option in options["nodes"]:
            if value := option["attributes"].get("value"):
                chosen = default if isinstance(default, list) else [default]
                values.append({"value": value, "default": value in map(str, chosen)})
                many = many or options["kind"] == "or"
    name = node["name"].removeprefix(prefix)
    if declared.get("type") == "size":
        # The unit its number has in the model. The page writes it as a size.
        name = name.removesuffix("_mb")
    kind = "size" if declared.get("type") == "size" else node["kind"]
    if key and not values and not kind:
        # A node that is there or not is a setting that is on or off.
        known = "default" in declared
        values = [
            {"value": "on", "default": known and bool(default)},
            {"value": "off", "default": known and not default},
        ]
    elif kind and isinstance(default, (int, float, str)) and default != "":
        shown = _size(default) if kind == "size" else str(default)
        values = [{"value": shown, "default": True}]
    return {
        "name": name.replace("_", " "),
        "setting": key,
        "help": str(declared.get("help") or "").strip(),
        "always": group == "mandatory",
        "many": many,
        "kind": kind,
        "values": values,
        "choices": _choices(node, schema, prefix),
    }


def _size(value) -> str:
    """A number of bytes in the largest unit that keeps it whole."""
    if not isinstance(value, int) or value <= 0:
        return str(value)
    for unit, bytes_ in (("GB", 1024**3), ("MB", 1024**2), ("KB", 1024)):
        if value % bytes_ == 0:
            return f"{value // bytes_} {unit}"
    return f"{value} B"

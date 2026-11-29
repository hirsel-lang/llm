"""Translate the BAML fixture types that have an equivalent Hirsel codec."""

from itertools import product
import re

from baml_source import Group, render, rust_string, split


class Unsupported(ValueError):
    pass


PRIMITIVES = {"int": "i64", "float": "f64", "string": "String", "bool": "bool", "null": "()"}
RESERVED = set("as bind bound break case const continue else enum error extern fail false fn for if in let match mut pub region return select self spawn take test true type use view while with".split())


def identifier(name):
    return re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", name) and name not in RESERVED


def attribute_kind(items, name):
    return name in items[items.index("@"):] if "@" in items else False


def parse_type(items):
    arms = list(split(items, "|", angles=True))
    if len(arms) > 1:
        types = tuple(parse_type(arm) for arm in arms)
        nonnull = tuple(ty for ty in types if ty != ("null",))
        if len(nonnull) < len(types):
            inner = nonnull[0] if len(nonnull) == 1 else ("union", *nonnull)
            return ("option", inner)
        return ("union", *types)
    head = items[0]
    if isinstance(head, Group):
        if len(items) != 1:
            raise ValueError(render(items))
        return ("list", parse_type(head.items)) if head.delimiter == "[" else parse_type(head.items)
    if head == "tuple":
        raise Unsupported("cut(tuples)")
    if head == "StreamState":
        raise Unsupported("untranslatable(BAML stream state)")
    if head == "bigint":
        raise Unsupported("untranslatable(BAML bigint)")
    if head == "map":
        key, value = split(items[2:-1], angles=True)
        if key != ("string",):
            raise Unsupported("untranslatable(non-string BAML map keys)")
        return ("map", parse_type(value))
    if len(items) == 3 and items[1] == ".":
        return ("enum", (items[2],))
    if len(items) == 1:
        if head in PRIMITIVES:
            return (head,)
        if head.startswith(('"', 'r"','r#')):
            value = rust_string(head)
            if not identifier(value):
                raise Unsupported("untranslatable(string literal outside Hirsel variant syntax)")
            return ("enum", (value,))
        if head in ("true", "false") or re.match(r"-?\d", head):
            raise Unsupported("untranslatable(numeric or boolean literal type)")
        return ("ref", head)
    if head == "Ty":
        raise Unsupported("untranslatable(BAML enum description matching)")
    raise ValueError(f"unsupported type syntax {render(items)}")


def parse_db(items):
    definitions = {}
    while items:
        kind, name, *rest = items
        if kind == "type":
            end = rest.index(";")
            definitions[name] = ("alias", tuple(rest[1:end]))
            items = tuple(rest[end + 1:])
        else:
            body, *rest = rest
            if kind not in ("class", "enum") or not isinstance(body, Group):
                raise ValueError(f"unsupported type definition {render(items)}")
            definitions[name] = (kind, body.items)
            items = tuple(rest)
    return definitions


class Translation:
    def __init__(self, db):
        self.db = parse_db(db)
        self.in_progress = {}
        self.recursive = set()

    def resolve(self, ty, consuming_depth=0):
        kind, *args = ty
        if kind == "ref":
            name = args[0]
            if name in self.in_progress:
                if self.db[name][0] == "alias":
                    raise Unsupported("untranslatable(recursive BAML type alias)")
                if consuming_depth <= self.in_progress[name] or name != next(reversed(self.in_progress)):
                    raise Unsupported("untranslatable(recursive BAML class needs a boxed or mutually recursive codec)")
                self.recursive.add(name)
                return ("self", name)
            self.in_progress[name] = consuming_depth
            definition, body = self.db[name]
            if definition == "alias":
                value = self.resolve(parse_type(body), consuming_depth)
            elif definition == "enum":
                variants = list(split(body))
                if any(attribute_kind(arm, "alias") or attribute_kind(arm, "description") for arm in variants):
                    raise Unsupported("untranslatable(BAML enum aliases or descriptions)")
                value = ("enum", tuple(arm[0] for arm in variants))
            else:
                if body[:2] == ("@", "@"):
                    raise Unsupported("untranslatable(BAML stream attributes)")
                fields = []
                for field in split(body, angles=True):
                    name_token, colon, *field_type = field
                    label = name_token.removeprefix("r#")
                    if colon != ":":
                        raise ValueError(render(field))
                    if attribute_kind(field, "alias"):
                        raise Unsupported("untranslatable(BAML field aliases)")
                    if attribute_kind(field, "stream") or attribute_kind(field, "skip"):
                        raise Unsupported("untranslatable(BAML stream attributes)")
                    if not identifier(label):
                        raise Unsupported("untranslatable(field name outside Hirsel record syntax)")
                    if "@" in field_type:
                        field_type = field_type[:field_type.index("@")]
                    fields.append((label, self.resolve(parse_type(tuple(field_type)), consuming_depth)))
                value = ("recursive_record", name, tuple(fields)) if name in self.recursive else ("record", tuple(fields))
            del self.in_progress[name]
            return value
        if kind in ("union", "option", "list", "map"):
            depth = consuming_depth + (kind in ("list", "map"))
            resolved = tuple(self.resolve(arm, depth) for arm in args)
            if kind == "union" and all(arm[0] == "enum" and len(arm[1]) == 1 for arm in resolved):
                return ("enum", tuple(dict.fromkeys(arm[1][0] for arm in resolved)))
            return (kind, *resolved)
        return ty


class CodecTypes:
    def __init__(self):
        self.names = {}
        self.definitions = []
        self.recursive = {}

    def name(self, ty):
        kind, *args = ty
        if kind in PRIMITIVES:
            return PRIMITIVES[kind]
        if kind == "self":
            return self.recursive[args[0]]
        if kind in ("list", "map", "option"):
            head = {"list": "List[", "map": "Map[String, ", "option": "Option["}[kind]
            return head + self.name(args[0]) + "]"
        if ty not in self.names:
            if kind == "recursive_record":
                name = f"CorpusType{len(self.names)}"
                self.names[ty] = name
                self.recursive[args[0]] = name
                declaration = self.record(args[1])
                del self.recursive[args[0]]
                self.definitions.append(f"type {name}: codec {declaration}")
                return name
            if kind == "record":
                declaration = self.record(args[0])
            elif kind == "enum":
                declaration = "= " + " | ".join(args[0])
                if len(args[0]) == 1:
                    declaration += "()"
            elif kind == "union":
                declaration = "= " + " | ".join(f"Arm{i}({self.name(arm)})" for i, arm in enumerate(args))
            else:
                raise ValueError(ty)
            name = f"CorpusType{len(self.names)}"
            self.names[ty] = name
            self.definitions.append(f"type {name}: codec {declaration}")
        return self.names[ty]

    def record(self, fields):
        return "{ " + ", ".join(f"{label}: {self.name(field)}" for label, field in fields) + " }"


def tagged(ty, value, recursive=None):
    """Enumerate nominal tags that preserve the upstream JSON value."""
    kind, *args = ty
    if kind == "self":
        return tagged(recursive[args[0]], value, recursive)
    if kind == "recursive_record":
        recursive = {**(recursive or {}), args[0]: ty}
        kind, args = "record", args[1:]
    if kind == "option":
        return [None] if value is None else tagged(args[0], value, recursive)
    if kind == "union":
        return [{f"Arm{i}": item} for i, variant in enumerate(args) for item in tagged(variant, value, recursive)]
    if kind == "record":
        fields = args[0]
        if not isinstance(value, dict) or set(value) != {label for label, _ in fields}:
            return []
        return [dict(zip(value, items, strict=True)) for items in product(
            *(tagged(dict(fields)[label], item, recursive) for label, item in value.items())
        )]
    if kind == "list":
        return [list(items) for items in product(*(tagged(args[0], item, recursive) for item in value))] if isinstance(value, list) else []
    if kind == "map":
        return [dict(zip(value, items, strict=True)) for items in product(
            *(tagged(args[0], item, recursive) for item in value.values())
        )] if isinstance(value, dict) else []
    fits = {
        "int": lambda: type(value) is int,
        "float": lambda: type(value) in (int, float),
        "string": lambda: isinstance(value, str),
        "bool": lambda: type(value) is bool,
        "null": lambda: value is None,
        "enum": lambda: isinstance(value, str) and value in args[0],
    }
    return [value] if fits[kind]() else []

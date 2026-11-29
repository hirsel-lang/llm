"""Read the Rust token-tree fixture dialect at the pinned BAML revision."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Group:
    delimiter: str
    items: tuple


LEX = re.compile(
    r'(?P<space>\s+)|(?P<line>//[^\n]*)|(?P<block>/\*)'
    r'|(?P<raw>r(?P<hash>\#*)".*?"(?P=hash))'
    r'|(?P<string>"(?:\\.|[^"\\])*")'
    r'|(?P<word>(?:r\#)?[a-zA-Z_$][\w$]*)'
    r'|(?P<number>-?\d[\d_]*(?:\.(?![.a-zA-Z_])[\d_]*)?(?:[eE][+-]?\d+)?)'
    r'|(?P<punct>.)',
    re.S,
)


def tokens(source):
    position = 0
    while position < len(source):
        match = LEX.match(source, position)
        position = match.end()
        if match.lastgroup == "block":
            depth = 1
            while depth:
                marker = re.search(r"/\*|\*/", source[position:])
                if not marker:
                    raise ValueError("unterminated Rust comment")
                depth += 1 if marker[0] == "/*" else -1
                position += marker.end()
        elif match.lastgroup not in ("space", "line"):
            yield match[0]


def groups(source):
    stack = [("", [])]
    close = {")": "(", "]": "[", "}": "{"}
    for token in tokens(source):
        if token in close.values():
            stack.append((token, []))
        elif token in close:
            opener, items = stack.pop()
            if opener != close[token]:
                raise ValueError(f"unbalanced Rust tokens near {token}")
            stack[-1][1].append(Group(opener, tuple(items)))
        else:
            stack[-1][1].append(token)
    if len(stack) != 1:
        raise ValueError("unclosed Rust group")
    return tuple(stack[0][1])


def render(items):
    close = {"(": ")", "[": "]", "{": "}"}
    return " ".join(
        item.delimiter + render(item.items) + close[item.delimiter]
        if isinstance(item, Group) else item for item in items
    )


def split(items, separator=",", *, angles=False):
    start = depth = 0
    for index, token in enumerate(items):
        if angles:
            depth += (token == "<") - (token == ">")
        if token == separator and not depth:
            yield items[start:index]
            start = index + 1
    if start < len(items):
        yield items[start:]


def rust_string(token):
    raw = re.fullmatch(r'r(\#*)"(.*)"\1', token, re.S)
    if raw:
        return raw[2]
    if not token.startswith('"'):
        raise ValueError(f"expected Rust string, found {token}")
    escapes = {'n': '\n', 'r': '\r', 't': '\t', '0': '\0', '"': '"', "'": "'", '\\': '\\'}

    def unescape(match):
        text = match[0][1:]
        if text.startswith("u"):
            return chr(int(text[2:-1].replace("_", ""), 16))
        if text.startswith("x"):
            return chr(int(text[1:], 16))
        if text.startswith("\n"):
            return ""
        return escapes[text]

    return re.sub(r'\\(?:u\{[\da-fA-F_]+\}|x[\da-fA-F]{2}|\n\s*|.)', unescape, token[1:-1], flags=re.S)


def macro(items, name):
    if len(items) != 3 or items[:2] != (name, "!") or not isinstance(items[2], Group):
        raise ValueError(f"expected {name}!, found {render(items)}")
    return items[2].items


def string_expr(items, constants=None):
    if len(items) == 1 and isinstance(items[0], str):
        return constants[items[0]] if constants and items[0] in constants else rust_string(items[0])
    return "".join(string_expr(part, constants) for part in split(macro(items, "concat")))


def json_expr(items):
    if items[:2] == ("vec", "!"):
        return json_expr((items[2],))
    if len(items) != 1:
        raise ValueError(f"expected one serde_json value, found {render(items)}")
    token = items[0]
    if isinstance(token, Group):
        if token.delimiter == "[":
            return [json_expr(part) for part in split(token.items)]
        if token.delimiter == "{":
            result = {}
            for field in split(token.items):
                key, colon, *value = field
                if colon != ":":
                    raise ValueError(f"invalid serde_json field: {render(field)}")
                result[rust_string(key) if key.startswith('"') else key] = json_expr(tuple(value))
            return result
        raise ValueError(f"unsupported serde_json value {render(items)}")
    if token in ("false", "true", "null"):
        return {"false": False, "true": True, "null": None}[token]
    if token.startswith(('"', 'r"','r#')):
        return rust_string(token)
    number = token.replace("_", "")
    return float(number) if any(mark in number for mark in ".eE") else int(number)


MACROS = {
    "test_deserializer": ("final", "value"),
    "test_failing_deserializer": ("final", "refused"),
    "test_partial_deserializer": ("partial", "value"),
    "test_partial_none_deserializer": ("partial", "pending"),
    "test_partial_failing_deserializer": ("partial", "refused"),
    "test_shape": ("shape", "assertion"),
    "test_chosen": ("chosen", "assertion"),
}


def substitute(items, values):
    for item in items:
        if isinstance(item, Group):
            yield Group(item.delimiter, tuple(substitute(item.items, values)))
        else:
            yield values.get(item, item)


def declarations(items):
    """Yield fixture calls and handwritten tests, without reading macro bodies as tests."""
    word_expansion = None
    index = 0
    while index < len(items):
        token = items[index]
        if token == "macro_rules" and items[index + 1] == "!":
            name, definition = items[index + 2:index + 4]
            if name == "word_unquoted_example":
                body = next(part for part in definition.items if isinstance(part, Group) and part.delimiter == "{")
                word_expansion = macro(body.items[:-1], "test_deserializer")
            index += 4
            continue
        if token == "word_unquoted_example" and items[index + 1] == "!":
            values = dict(zip(("$name", "$sentence", "$expected"), (arg[0] for arg in split(items[index + 2].items)), strict=True))
            yield "test_deserializer", tuple(substitute(word_expansion, values))
            index += 3
            continue
        if isinstance(token, str) and token in MACROS and items[index + 1] == "!":
            yield token, items[index + 2].items
            index += 3
            continue
        if token == "#" and items[index + 1] == Group("[", ("test",)):
            marker, name, parameters, body = items[index + 2:index + 6]
            if marker != "fn" or parameters != Group("(", ()) or body.delimiter != "{":
                raise ValueError(f"unrecognized test function {name}")
            yield "function", (name, body)
            index += 6
            continue
        if token == "mod" and isinstance(items[index + 2], Group):
            yield from declarations(items[index + 2].items)
            index += 3
            continue
        index += 1


def source_databases(items):
    databases = {}
    for index, token in enumerate(items):
        if token == "fn":
            tail = items[index + 1:]
            body = next((part for part in tail if isinstance(part, Group) and part.delimiter == "{"), None)
            if body:
                expression = body.items
                if expression[:3] == ("crate", ":", ":"):
                    expression = expression[3:]
                if expression[:2] == ("baml_db", "!"):
                    databases[tail[0]] = macro(expression, "baml_db")
    return databases


def extract(path, source):
    tree = groups(source)
    databases = source_databases(tree)
    constants = {}
    for index, token in enumerate(tree):
        if token == "const":
            declaration = next(split(tree[index + 1:], ";"))
            equals = declaration.index("=")
            constants[declaration[0]] = string_expr(declaration[equals + 1:])
    for kind, items in declarations(tree):
        if kind == "function":
            name, body = items
            body_tokens = body.items
            db_at = next((i for i, token in enumerate(body_tokens) if token == "baml_db"), None)
            ty_at = next((i for i, token in enumerate(body_tokens) if token == "baml_ty"), None)
            json_at = next((i for i, token in enumerate(body_tokens) if token == "json" and body_tokens[i + 1] == "!"), None)
            if json_at is not None and db_at is not None and ty_at is not None:
                db = macro(body_tokens[db_at:db_at + 3], "baml_db")
                ty = macro(body_tokens[ty_at:ty_at + 3], "baml_ty")
                raw = body_tokens[body_tokens.index("raw") + 2]
                yield {
                    "source": path, "case": name, "mode": "partial", "input": rust_string(raw),
                    "baml": {"kind": "value", "value": json_expr(body_tokens[json_at + 2].items)},
                    "baml_shape": {"root": render(ty), "definitions": render(db)},
                }, ty, db
                continue
            yield {
                "source": path, "case": name, "mode": "assertion",
                "input": {"rust": render(body.items)},
                "baml": {"kind": "rust assertion", "value": render(body.items)},
                "baml_shape": None,
            }, (), ()
            continue
        mode, expected = MACROS[kind]
        name, raw, target, *rest = split(items)
        if kind == "test_shape":
            done, value = rest
            db = ()
            mode = "final" if done == ("true",) else "partial"
        else:
            db_expr = rest[0]
            if len(db_expr) == 2 and db_expr[1] == Group("(", ()):
                db = databases[db_expr[0]]
            else:
                db = macro(db_expr, "baml_db")
            value = rest[1] if len(rest) > 1 else ()
            if kind == "test_chosen":
                mode = "final"
        ty = macro(target, "baml_ty") if target[:2] == ("baml_ty", "!") else target
        baml = {"kind": expected}
        if value:
            baml["value"] = json_expr(value)
        if kind == "test_chosen":
            baml["selects"] = "leftmost" if len(rest) > 2 else "specific arm"
        yield {
            "source": path, "case": name[0], "mode": mode, "input": string_expr(raw, constants),
            "baml": baml, "baml_shape": {"root": render(ty), "definitions": render(db)},
        }, ty, db

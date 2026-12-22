"""Small, read-only subset of entity SNBT used by probes and combat."""
import json
import math
import re

TOKEN = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[{}\[\]:,]|[^\s{}\[\]:,"']+''')


def compound(raw):
    """Read nested compounds without combining sibling colour and text fields."""
    # Typed arrays such as UUID:[I; 1,2,3,4] may include whitespace.
    tokens = iter(TOKEN.findall(raw or ""))

    def string(t):
        if t.startswith('"'):
            return json.loads(t)
        return t[1:-1].replace("\\'", "'") if t.startswith("'") else t

    def read(t, depth):
        if depth > 40:
            raise ValueError
        if t not in ("{", "["):
            return string(t)
        end, result = ("}", {}) if t == "{" else ("]", [])
        key = next(tokens)
        if t == "[" and key in ("I;", "B;", "L;"):
            key = next(tokens)
        while key != end:
            if t == "{":
                if next(tokens) != ":":
                    raise ValueError
                result[string(key)] = read(next(tokens), depth+1)
            else:
                result.append(read(key, depth+1))
            key = next(tokens)
            if key == ",":
                key = next(tokens)
            elif key != end:
                raise ValueError
        return result

    try:
        value = read(next(tokens), 0)
        if isinstance(value, dict) and next(tokens, None) is None:
            return value
    except (ValueError, StopIteration):
        pass
    return {}


def number(v):
    try:
        n = float(str(v).rstrip("fFdD"))
        if math.isfinite(n):
            return n
    except ValueError:
        pass


def dimensions(data):
    w, h = number(data.get("width")), number(data.get("height"))
    if w and h and 0 < w <= 64 and 0 < h <= 64:
        return w, h


def components(data):
    names, colors, fonts, texts = [], [], [], []

    def walk(node):
        if isinstance(node, dict):
            color, font = node.get("color"), node.get("font")
            if isinstance(color, str):
                colors.append(color)
            if isinstance(font, str):
                fonts.append(font)
            text = node.get("text")
            if isinstance(text, str):
                texts.append(text)
                if color == "red" and re.search("[a-zA-Z]", text):
                    names.append(text)
            elif isinstance(text, (list, dict)):
                walk(text)
            walk(node.get("extra"))
        elif isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, str):
            texts.append(node)

    walk(data.get("text"))
    return names, colors, fonts, texts


def summary(kind, eid, pos, raw):
    data = compound(raw)
    row = dict(kind=kind, id=eid, position=pos, mob_label=False)
    if kind == "interaction":
        row.update(width=number(data.get("width")), height=number(data.get("height")))
    transform = data.get("transformation")
    if isinstance(transform, dict):
        for key in ("translation", "scale"):
            v = transform.get(key)
            if isinstance(v, list) and len(v) == 3 and all(number(x) is not None for x in v):
                row[key] = list(map(number, v))
    if kind == "text_display":
        names, colors, fonts, texts = components(data)
        glyphs = "".join(c for s in texts for c in s if c == " " or
                         0xe000 <= ord(c) <= 0xf8ff or 0xc0000 <= ord(c) <= 0x10fffd)
        row.update(colors=colors[:8], fonts=fonts[:8], mob_label=bool(names),
                   glyphs=glyphs.strip()[:128])
        if "dark_red" in colors and "minecraft:language/five" in fonts:
            row["damage"] = next((int(s) for s in texts if re.fullmatch("[0-9]{1,8}", s)), None)
    return row

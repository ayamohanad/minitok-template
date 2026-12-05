from __future__ import annotations

import string
from dataclasses import dataclass

from .automata import EPS, NFA


class RegexSyntaxError(ValueError):
    pass


@dataclass
class _Node:
    kind: str
    value: str = ""
    children: list["_Node"] | None = None


def parse(regex: str) -> _Node:
    if not isinstance(regex, str) or regex == "":
        raise RegexSyntaxError("Regular expression must be a non-empty string.")

    pos = 0
    n = len(regex)

    def parse_union() -> _Node:
        nonlocal pos
        branches = [parse_concat()]
        while pos < n and regex[pos] == "|":
            pos += 1
            branches.append(parse_concat())
        if len(branches) == 1:
            return branches[0]
        return _Node(kind="union", children=branches)

    def parse_concat() -> _Node:
        nonlocal pos
        items: list[_Node] = []
        while pos < n and regex[pos] not in ("|", ")"):
            items.append(parse_star())
        if not items:
            raise RegexSyntaxError(f"Empty branch or unexpected operator at position {pos} in {regex!r}")
        if len(items) == 1:
            return items[0]
        return _Node(kind="concat", children=items)

    def parse_star() -> _Node:
        nonlocal pos
        is_grouped = pos < n and regex[pos] == "("
        node = parse_atom()
        while pos < n and regex[pos] == "*":
            pos += 1
            kind = "star" if is_grouped else "plus"
            node = _Node(kind=kind, children=[node])
        return node

    def parse_atom() -> _Node:
        nonlocal pos
        if pos >= n:
            raise RegexSyntaxError(f"Unexpected end of regex in {regex!r}")

        ch = regex[pos]

        if ch == "(":
            pos += 1
            inner = parse_union()
            if pos >= n or regex[pos] != ")":
                raise RegexSyntaxError(f"Unclosed '(' in {regex!r}")
            pos += 1
            return inner

        if ch == ")" or ch == "|" or ch == "*":
            raise RegexSyntaxError(f"Unexpected '{ch}' at position {pos} in {regex!r}")

        if ch == "\\":
            pos += 1
            if pos >= n:
                raise RegexSyntaxError(f"Trailing backslash in {regex!r}")
            escaped = regex[pos]
            pos += 1
            return _Node(kind="literal", value=escaped)

        if ch == "<":
            close_idx = regex.find(">", pos + 1)
            if close_idx != -1:
                inner_tag = regex[pos + 1 : close_idx]
                if inner_tag.isalpha():
                    tag = regex[pos : close_idx + 1]
                    if tag == "<letter>":
                        pos = close_idx + 1
                        return _Node(kind="class", value="letter")
                    if tag == "<digit>":
                        pos = close_idx + 1
                        return _Node(kind="class", value="digit")
                    raise RegexSyntaxError(f"Unknown character class {tag!r} in {regex!r}")

        pos += 1
        return _Node(kind="literal", value=ch)

    ast = parse_union()
    if pos != n:
        raise RegexSyntaxError(f"Unexpected '{regex[pos]}' at position {pos} in {regex!r}")
    return ast


def compile_regex(regex: str) -> NFA:
    ast = parse(regex)

    next_state = 0
    states: set[int] = set()
    alphabet: set[str] = set()
    transitions: dict[int, dict[str, set[int]]] = {}

    def new_state() -> int:
        nonlocal next_state
        s = next_state
        next_state += 1
        states.add(s)
        transitions[s] = {}
        return s

    def add_trans(src: int, sym: str, dst: int) -> None:
        if sym != EPS:
            alphabet.add(sym)
        transitions[src].setdefault(sym, set()).add(dst)

    def build(node: _Node) -> tuple[int, int]:
        if node.kind == "literal":
            s = new_state()
            e = new_state()
            add_trans(s, node.value, e)
            return s, e

        if node.kind == "class":
            s = new_state()
            e = new_state()
            chars = string.ascii_letters if node.value == "letter" else string.digits
            for c in chars:
                add_trans(s, c, e)
            return s, e

        if node.kind == "concat":
            assert node.children
            first_s, prev_e = build(node.children[0])
            for child in node.children[1:]:
                cs, ce = build(child)
                add_trans(prev_e, EPS, cs)
                prev_e = ce
            return first_s, prev_e

        if node.kind == "union":
            assert node.children
            s = new_state()
            e = new_state()
            for child in node.children:
                cs, ce = build(child)
                add_trans(s, EPS, cs)
                add_trans(ce, EPS, e)
            return s, e

        if node.kind == "plus":
            assert node.children and len(node.children) == 1
            s = new_state()
            e = new_state()
            cs, ce = build(node.children[0])
            add_trans(s, EPS, cs)
            add_trans(ce, EPS, cs)
            add_trans(ce, EPS, e)
            return s, e

        if node.kind == "star":
            assert node.children and len(node.children) == 1
            s = new_state()
            e = new_state()
            cs, ce = build(node.children[0])
            add_trans(s, EPS, cs)
            add_trans(s, EPS, e)
            add_trans(ce, EPS, cs)
            add_trans(ce, EPS, e)
            return s, e

        raise RegexSyntaxError(f"Unknown AST node kind: {node.kind!r}")

    start_state, accept_state = build(ast)
    return NFA(
        states=states,
        alphabet=alphabet,
        transitions=transitions,
        start=start_state,
        accepts={accept_state},
    )

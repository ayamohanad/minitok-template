from __future__ import annotations

from dataclasses import dataclass, field

EPS = ""


class ScanError(ValueError):
    def __init__(self, message: str, position: int):
        super().__init__(message)
        self.position = position


@dataclass
class NFA:
    states: set[int] = field(default_factory=set)
    alphabet: set[str] = field(default_factory=set)
    transitions: dict[int, dict[str, set[int]]] = field(default_factory=dict)
    start: int = 0
    accepts: set[int] = field(default_factory=set)

    def simulate(self, s: str) -> bool:
        current = eps_closure(self, {self.start})
        for ch in s:
            next_states: set[int] = set()
            for state in current:
                targets = self.transitions.get(state, {}).get(ch)
                if targets:
                    next_states.update(targets)
            current = eps_closure(self, next_states)
            if not current:
                return False
        return bool(current & self.accepts)


@dataclass
class DFA:
    states: set[int] = field(default_factory=set)
    alphabet: set[str] = field(default_factory=set)
    transitions: dict[int, dict[str, int]] = field(default_factory=dict)
    start: int = 0
    accepts: dict[int, str] = field(default_factory=dict)

    def simulate(self, s: str) -> str | None:
        current: int | None = self.start
        for ch in s:
            if current is None:
                return None
            current = self.transitions.get(current, {}).get(ch)
        if current is None:
            return None
        return self.accepts.get(current)


@dataclass
class Token:
    type: str
    lexeme: str
    position: int


def eps_closure(nfa: NFA, states: set[int]) -> set[int]:
    closure = set(states)
    stack = list(states)
    while stack:
        state = stack.pop()
        for nxt in nfa.transitions.get(state, {}).get(EPS, ()):
            if nxt not in closure:
                closure.add(nxt)
                stack.append(nxt)
    return closure


def determinize(nfa: NFA, label_of: dict[int, str], priority: list[str]) -> DFA:
    start_set = frozenset(eps_closure(nfa, {nfa.start}))
    state_ids = {start_set: 0}
    pending = [start_set]

    dfa = DFA()
    dfa.start = 0
    dfa.alphabet = nfa.alphabet - {EPS}

    while pending:
        current = pending.pop(0)
        current_id = state_ids[current]

        dfa.states.add(current_id)
        dfa.transitions[current_id] = {}

        labels = {
            label_of[state]
            for state in current
            if state in nfa.accepts and state in label_of
        }

        for label in priority:
            if label in labels:
                dfa.accepts[current_id] = label
                break

        for ch in sorted(dfa.alphabet):
            targets = set()
            for state in current:
                targets.update(
                    nfa.transitions.get(state, {}).get(ch, set())
                )

            if not targets:
                continue

            next_set = frozenset(eps_closure(nfa, targets))

            if next_set not in state_ids:
                state_ids[next_set] = len(state_ids)
                pending.append(next_set)

            dfa.transitions[current_id][ch] = state_ids[next_set]

    return dfa


def build_token_dfa(spec: "TokenSpec") -> DFA:
    from .regex_compiler import compile_regex

    combined_start = 0
    next_id = 1
    states: set[int] = {combined_start}
    alphabet: set[str] = set()
    transitions: dict[int, dict[str, set[int]]] = {combined_start: {EPS: set()}}
    accepts: set[int] = set()
    label_of: dict[int, str] = {}
    priority: list[str] = []

    for tok_cls in spec.classes:
        priority.append(tok_cls.name)
        sub_nfa = compile_regex(tok_cls.regex)
        alphabet.update(sub_nfa.alphabet - {EPS})

        remap: dict[int, int] = {}
        for old_s in sorted(sub_nfa.states):
            remap[old_s] = next_id
            states.add(next_id)
            transitions[next_id] = {}
            next_id += 1

        transitions[combined_start][EPS].add(remap[sub_nfa.start])

        for old_src, edges in sub_nfa.transitions.items():
            new_src = remap[old_src]
            for sym, dsts in edges.items():
                mapped_dsts = {remap[d] for d in dsts}
                transitions[new_src].setdefault(sym, set()).update(mapped_dsts)

        for old_acc in sub_nfa.accepts:
            new_acc = remap[old_acc]
            accepts.add(new_acc)
            label_of[new_acc] = tok_cls.name

    combined_nfa = NFA(
        states=states,
        alphabet=alphabet,
        transitions=transitions,
        start=combined_start,
        accepts=accepts,
    )
    return determinize(combined_nfa, label_of, priority)


def scan(dfa: DFA, spec: "TokenSpec", text: str) -> list[Token]:
    skip_names = {cls.name for cls in spec.classes if getattr(cls, "skip", False)}
    tokens: list[Token] = []
    pos = 0
    n = len(text)

    while pos < n:
        state: int | None = dfa.start
        last_accept_label: str | None = dfa.accepts.get(state)
        last_accept_end: int | None = pos if last_accept_label is not None else None

        idx = pos
        while idx < n:
            ch = text[idx]
            nxt = dfa.transitions.get(state, {}).get(ch)
            if nxt is None:
                break
            state = nxt
            idx += 1
            if state in dfa.accepts:
                last_accept_label = dfa.accepts[state]
                last_accept_end = idx

        if last_accept_label is None or last_accept_end is None or last_accept_end == pos:
            raise ScanError(f"Unexpected character {text[pos]!r} at position {pos}", pos)

        lexeme = text[pos:last_accept_end]
        if last_accept_label not in skip_names:
            tokens.append(Token(type=last_accept_label, lexeme=lexeme, position=pos))
        pos = last_accept_end

    return tokens

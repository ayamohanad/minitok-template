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
        current = self.start

        for ch in s:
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

    combined = NFA()
    combined.start = 0
    combined.states.add(0)
    combined.transitions[0] = {EPS: set()}

    label_of = {}
    next_state = 1

    for token in spec.tokens:
        nfa = compile_regex(token.regex)

        mapping = {}

        for state in sorted(nfa.states):
            mapping[state] = next_state
            next_state += 1

        combined.states.update(mapping.values())
        combined.alphabet.update(nfa.alphabet)

        for state, edges in nfa.transitions.items():
            combined.transitions[mapping[state]] = {
                ch: {mapping[t] for t in targets}
                for ch, targets in edges.items()
            }

        combined.transitions[0][EPS].add(
            mapping[nfa.start]
        )

        for state in nfa.accepts:
            new_state = mapping[state]
            combined.accepts.add(new_state)
            label_of[new_state] = token.name

    return determinize(combined, label_of, spec.names)

def scan(dfa: DFA, spec: "TokenSpec", text: str) -> list[Token]:
    tokens = []
    position = 0
    skip_names = {t.name for t in spec.tokens if t.skip}

    while position < len(text):
        current = dfa.start
        last_accept = None
        last_end = position
        i = position

        while i < len(text):
            current = dfa.transitions.get(current, {}).get(text[i])

            if current is None:
                break

            i += 1

            if current in dfa.accepts:
                last_accept = dfa.accepts[current]
                last_end = i

        if last_accept is None:
            raise ScanError("Invalid token", position)

        if last_accept not in skip_names:
            tokens.append(
                Token(last_accept, text[position:last_end], position)
            )

        position = last_end

    return tokens

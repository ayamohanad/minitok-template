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
    raise NotImplementedError("determinize is not implemented yet")


def build_token_dfa(spec: "TokenSpec") -> DFA:
    raise NotImplementedError("build_token_dfa is not implemented yet")


def scan(dfa: DFA, spec: "TokenSpec", text: str) -> list[Token]:
    raise NotImplementedError("scan is not implemented yet")

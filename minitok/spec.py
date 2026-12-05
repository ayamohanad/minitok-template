from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class SpecError(ValueError):
    pass


@dataclass
class TokenClass:
    name: str
    regex: str
    skip: bool = False


@dataclass
class TokenSpec:
    tokens: list[TokenClass] = field(default_factory=list)

    @property
    def names(self) -> list[str]:
        return [t.name for t in self.tokens]


def _validate_regex_surface(regex: str) -> None:
    if not isinstance(regex, str) or regex == "":
        raise SpecError("Token regex must be a non-empty string.")

    depth = 0
    i = 0
    n = len(regex)
    while i < n:
        ch = regex[i]
        if ch == "\\":
            if i + 1 >= n:
                raise SpecError(f"Trailing backslash in regex: {regex!r}")
            i += 2
            continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise SpecError(f"Unbalanced closing parenthesis in regex: {regex!r}")
        elif ch == "<":
            close_idx = regex.find(">", i + 1)
            if close_idx != -1:
                inner = regex[i + 1 : close_idx]
                if inner.isalpha():
                    tag = regex[i : close_idx + 1]
                    if tag not in ("<letter>", "<digit>"):
                        raise SpecError(f"Unknown shorthand class {tag!r} in regex: {regex!r}")
                    i = close_idx + 1
                    continue
        i += 1

    if depth != 0:
        raise SpecError(f"Unbalanced parentheses in regex: {regex!r}")

    try:
        from .regex_compiler import RegexSyntaxError, parse
        try:
            parse(regex)
        except NotImplementedError:
            pass
        except RegexSyntaxError as exc:
            raise SpecError(f"Invalid regex {regex!r}: {exc}") from exc
    except ImportError:
        pass


def load_spec(source: str | Path) -> TokenSpec:
    raw_text: str
    if isinstance(source, Path):
        try:
            raw_text = source.read_text(encoding="utf-8")
        except OSError as exc:
            raise SpecError(f"Could not read spec file {source}: {exc}") from exc
    elif isinstance(source, str):
        stripped = source.lstrip()
        if stripped.startswith("{") or stripped.startswith("["):
            raw_text = source
        else:
            path = Path(source)
            try:
                raw_text = path.read_text(encoding="utf-8")
            except OSError as exc:
                raise SpecError(f"Could not read spec file {source}: {exc}") from exc
    else:
        raise SpecError("Spec source must be a file path or JSON string.")

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise SpecError(f"Malformed JSON in token specification: {exc}") from exc

    if not isinstance(data, dict) or "tokens" not in data:
        raise SpecError("Token specification JSON must be an object with a 'tokens' list.")

    tokens_raw = data["tokens"]
    if not isinstance(tokens_raw, list) or len(tokens_raw) == 0:
        raise SpecError("Token specification 'tokens' must be a non-empty list.")

    seen_names: set[str] = set()
    parsed_tokens: list[TokenClass] = []

    for idx, entry in enumerate(tokens_raw):
        if not isinstance(entry, dict):
            raise SpecError(f"Token entry at index {idx} must be a JSON object.")

        name = entry.get("name")
        regex = entry.get("regex")
        skip = entry.get("skip", False)

        if not isinstance(name, str) or not name.strip():
            raise SpecError(f"Token entry at index {idx} is missing a valid 'name'.")
        if name in seen_names:
            raise SpecError(f"Duplicate token name: {name!r}")
        seen_names.add(name)

        if not isinstance(skip, bool):
            raise SpecError(f"Token {name!r} has non-boolean 'skip' value.")

        _validate_regex_surface(regex)
        parsed_tokens.append(TokenClass(name=name, regex=regex, skip=skip))

    return TokenSpec(tokens=parsed_tokens)

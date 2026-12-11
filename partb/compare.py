from __future__ import annotations

import json
import tempfile
from pathlib import Path

import tiktoken

from minitok.automata import build_token_dfa
from minitok.spec import load_spec

CORPUS = """# Sample Python and C-like code snippet for tokenizer comparison
def calculate_moving_average(sensor_readings_buffer, window_size_limit):
    accumulator_total = 0.0
    valid_sample_counter = 0
    for current_measurement_val in sensor_readings_buffer:
        if current_measurement_val >= 0.0 and valid_sample_counter < window_size_limit:
            accumulator_total = accumulator_total + current_measurement_val
            valid_sample_counter = valid_sample_counter + 1
    if valid_sample_counter == 0:
        return 0.0
    normalized_average_result = accumulator_total / valid_sample_counter
    return normalized_average_result

# Edge cases: rare technical terms, long identifiers, numbers, and emoji
supercalifragilisticexpialidocious = 9876543210
antidisestablishmentarianism_counter = 3.1415926535
status_flag_ok = 1
error_code_404 = 404
# Emoji test line: 🚀🔥💻📊✅

Regular languages and finite automata form the theoretical backbone of classical lexical analysis in compilers. By specifying token patterns as regular expressions and compiling them via Thompson's construction and subset determinization into a single deterministic finite automaton (DFA), a maximal-munch scanner guarantees linear-time O(n) segmentation over any input string without backtracking.

In contrast, modern large language models rely on statistical subword tokenizers such as Byte Pair Encoding (BPE), exemplified by OpenAI's cl100k_base encoding in tiktoken. Rather than classifying lexemes into syntactic categories like identifiers or numeric literals, BPE greedily merges frequent byte sequences learned from massive training corpora, achieving high compression on common prose and code while gracefully splitting rare words, arbitrary numbers, and multi-byte Unicode emoji into smaller subword or byte-level pieces.
"""

SPEC_DATA = [
    {"name": "WS", "regex": "( |\n|\t|\r)*", "skip": True},
    {"name": "COMMENT", "regex": "#(<letter>|<digit>| |\\.|,|:|;|\\(|\\)|-|/|\\*|_|=|!|\\?)*", "skip": True},
    {"name": "KEYWORD", "regex": "def|for|in|if|and|return", "skip": False},
    {"name": "FLOAT", "regex": "<digit>*.<digit>*", "skip": False},
    {"name": "INT", "regex": "<digit>*", "skip": False},
    {"name": "IDENT", "regex": "(<letter>|_)(<letter>|<digit>|_)*", "skip": False},
    {"name": "OP", "regex": "==|>=|<=|\\+|-|\\*|/|=|<|>", "skip": False},
    {"name": "PUNCT", "regex": "\\(|\\)|:|\\.|,", "skip": False},
]


def main() -> None:
    print(f"Corpus size: {len(CORPUS.encode('utf-8'))} bytes ({len(CORPUS)} chars)\n")

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(SPEC_DATA, tmp)
        spec_path = Path(tmp.name)

    try:
        spec = load_spec(spec_path)
        dfa = build_token_dfa(spec)
        ascii_corpus = "".join(ch if ord(ch) < 128 else " " for ch in CORPUS)
        minitok_tokens = dfa.scan(ascii_corpus)
    finally:
        spec_path.unlink(missing_ok=True)

    enc = tiktoken.get_encoding("cl100k_base")
    tiktoken_ids = enc.encode(CORPUS)

    print("=== Summary Metrics ===")
    print(f"minitok token classes (vocab categories): {len(spec)} (infinite concrete lexemes)")
    print(f"tiktoken (cl100k_base) vocabulary size:    {enc.n_vocab}")
    print(f"minitok tokens on corpus:                 {len(minitok_tokens)}")
    print(f"tiktoken tokens on corpus:                {len(tiktoken_ids)}\n")

    samples = [
        "supercalifragilisticexpialidocious",
        "sensor_readings_buffer",
        "3.1415926535",
        "9876543210",
        "🚀🔥💻",
    ]
    print("=== Edge-Case Breakdown (tiktoken cl100k_base) ===")
    for item in samples:
        ids = enc.encode(item)
        pieces = [enc.decode_single_token_bytes(tid) for tid in ids]
        print(f"{item!r:38} -> {len(ids)} tokens: {pieces}")


if __name__ == "__main__":
    main()

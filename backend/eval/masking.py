"""Score how well private details are masked. Run from backend: python -m eval.masking

Caught (recall): of the private values in the texts, the share that was masked completely.
Correct (precision): of the parts that were masked, the share that really was private.
"""

import argparse
import re
from collections import defaultdict
from pathlib import Path

from app.services.guardrails import find_private

TEXTS = Path(__file__).with_name("masking_texts.txt")
_MARK = re.compile(r"\[\[(\w+)\|(.+?)\]\]")


def load_texts() -> dict[str, list[tuple[str, list[tuple[int, int, str]]]]]:
    """The labelled texts of each part, as (text without marks, private spans)."""
    parts, current = {}, None
    for line in TEXTS.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("== "):
            current = parts.setdefault(line.strip("= "), [])
            continue
        text, private, position = "", [], 0
        for match in _MARK.finditer(line):
            text += line[position:match.start()]
            private.append((len(text), len(text) + len(match[2]), match[1]))
            text += match[2]
            position = match.end()
        current.append((text + line[position:], private))
    return parts


def score(texts) -> dict:
    kinds = defaultdict(lambda: [0, 0])  # kind -> caught, total
    correct = masked = 0
    missed, extra = [], []
    for text, private in texts:
        found = find_private(text)
        for start, end, kind in private:
            caught = any(s <= start and end <= e for s, e, _ in found)
            kinds[kind][0] += caught
            kinds[kind][1] += 1
            if not caught:
                missed.append(f"{kind}: {text}")
        for start, end, label in found:
            is_private = any(start < e and s < end for s, e, _ in private)
            masked += 1
            correct += is_private
            if not is_private:
                extra.append(f"{label} {text[start:end]!r}: {text}")
    caught, total = (sum(column) for column in zip(*kinds.values()))
    return {
        "texts": len(texts), "caught": caught, "total": total, "recall": caught / total,
        "correct": correct, "masked": masked, "precision": correct / masked if masked else 1.0,
        "kinds": dict(kinds), "missed": missed, "extra": extra,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--part", choices=["development", "held-out"], help="score one part only")
    parser.add_argument("--details", action="store_true", help="list every miss and every wrong mask")
    options = parser.parse_args()

    for part, texts in load_texts().items():
        if options.part and part != options.part:
            continue
        result = score(texts)
        print(f"\n{part}: {result['texts']} texts")
        print(f"  Caught  (recall)    {result['caught']}/{result['total']} = {result['recall']:.1%}")
        print(f"  Correct (precision) {result['correct']}/{result['masked']} = {result['precision']:.1%}")
        for kind, (caught, total) in sorted(result["kinds"].items()):
            print(f"    {kind:16} {caught}/{total}")
        if options.details:
            for title in ("missed", "extra"):
                for line in result[title]:
                    print(f"  {title}: {line}")


if __name__ == "__main__":
    main()

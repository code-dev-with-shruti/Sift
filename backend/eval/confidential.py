"""Check which files are kept away from the AI model. Run from backend: python -m eval.confidential"""

from pathlib import Path

from app.services.confidential import must_stay_private

FILES = Path(__file__).with_name("confidential_files.txt")


def load_files() -> dict[str, list[tuple[bool, str, str]]]:
    """The files of each part, as (is private, name, text)."""
    parts = {}
    for section in FILES.read_text(encoding="utf-8").split("\n## ")[1:]:
        part, _, files = section.partition("\n")
        parts[part] = []
        for file in files.split("=== ")[1:]:
            header, _, text = file.partition("\n")
            kind, name = header.split(" | ")
            parts[part].append((kind == "private", name, text.strip()))
    return parts


def score(files) -> dict:
    wrong = [(private, name) for private, name, text in files if must_stay_private(name, text) != private]
    return {
        "private": sum(private for private, _, _ in files),
        "ordinary": sum(not private for private, _, _ in files),
        "sent": [name for private, name in wrong if private],
        "blocked": [name for private, name in wrong if not private],
    }


def main() -> None:
    for part, files in load_files().items():
        result = score(files)
        print(f"\n{part}")
        print(f"  Private files that would be sent:  {len(result['sent'])} of {result['private']} {result['sent'] or ''}")
        print(f"  Ordinary files kept back:          {len(result['blocked'])} of {result['ordinary']} {result['blocked'] or ''}")


if __name__ == "__main__":
    main()

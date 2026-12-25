"""Keep relative links and headings navigable in the GitHub repository."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_internal_links():
    for source in [*ROOT.glob("*.md"), *ROOT.joinpath("docs").glob("*.md")]:
        text = source.read_text(encoding="utf8")
        for url in re.findall(r"\]\(([^)]+)\)", text):
            if url.startswith("https://"):
                continue
            href, _, anchor = url.partition("#")
            path = (source.parent / href).resolve()
            assert path.is_relative_to(ROOT) and path.exists(), (source, url)
            if anchor:
                headings = re.findall(r"^#+ (.*)$", path.read_text(encoding="utf8"), re.MULTILINE)
                slugs = [re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings]
                assert anchor in slugs, (source, url)

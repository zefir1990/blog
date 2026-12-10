import argparse
import re
import sys
import urllib.error
from typing import Dict, List, Optional, Tuple

from blogApi import (
    BlogApiError,
    RustyBloggerClient,
    configured_sites,
    load_environment_file,
    repository_directory,
)

TITLE_PATTERN = re.compile(r"\{:([A-Za-z0-9_-]+)\}(.*?)\{:\}", re.DOTALL)
SECTION_START_PATTERN = re.compile(r"^\{:([A-Za-z0-9_-]+)\}(.*)$")
SECTION_END_PATTERN = re.compile(r"^\{:\}$")


def parse_categories(line: str) -> List[str]:
    value = line.strip()
    if value.startswith("Categories:"):
        value = value[len("Categories:"):]
    categories: List[str] = []
    for raw_category in re.split(r"[,|]", value):
        category = raw_category.strip().lower()
        if category and category not in categories:
            categories.append(category)
    return categories


def parse_titles(title_line: str) -> Dict[str, str]:
    titles: Dict[str, str] = {}
    for match in TITLE_PATTERN.finditer(title_line):
        language = match.group(1).strip().lower()
        title = match.group(2).strip()
        if language and title:
            titles[language] = title
    return titles


def parse_sections(lines: List[str]) -> Dict[str, str]:
    sections: Dict[str, str] = {}
    current_language: Optional[str] = None
    current_lines: List[str] = []
    for line in lines:
        stripped_line = line.strip()
        start_match = SECTION_START_PATTERN.match(line.lstrip())
        if start_match:
            if current_language is not None:
                raise ValueError(f"language section {current_language} is not closed")
            current_language = start_match.group(1).strip().lower()
            current_lines = []
            remainder = start_match.group(2)
            if remainder:
                current_lines.append(remainder)
            continue
        if SECTION_END_PATTERN.match(stripped_line):
            if current_language is not None:
                sections[current_language] = "\n".join(current_lines).strip()
                current_language = None
                current_lines = []
            continue
        if current_language is not None:
            current_lines.append(line)
    if current_language is not None:
        raise ValueError(f"language section {current_language} is not closed")
    return sections


def parse_compiled_post(path: str) -> Tuple[str, List[str], Dict[str, str], Dict[str, str]]:
    with open(path, "r", encoding="utf-8") as file:
        lines = file.read().splitlines()
    if len(lines) < 4:
        raise ValueError("compiled post must contain slug, title, categories and a language section")
    slug = lines[0].strip()
    if not slug:
        raise ValueError("compiled post slug is empty")
    categories = parse_categories(lines[2])
    titles = parse_titles(lines[1])
    sections = parse_sections(lines[3:])
    if not sections:
        raise ValueError("compiled post contains no language sections")
    return slug, categories, titles, sections


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or update RustyBlogger post variants.")
    parser.add_argument("--post", required=True, help="Path to the compiled post file.")
    args = parser.parse_args()

    load_environment_file(repository_directory())

    try:
        sites = configured_sites()
    except BlogApiError as error:
        print(error, file=sys.stderr)
        return 1

    try:
        slug, categories, titles, sections = parse_compiled_post(args.post)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1

    failures = 0
    for site in sites:
        client = RustyBloggerClient(site)
        for language, body_html in sections.items():
            title = titles.get(language)
            if not title:
                print(f"{site.site_url} {language}: skipped, title is missing", file=sys.stderr)
                failures += 1
                continue
            post = {
                "slug": slug,
                "language": language,
                "title": title,
                "categories": categories,
                "body_html": body_html,
                "source_path": f"{slug}.txt",
            }
            try:
                client.upsert_post(post)
            except (BlogApiError, OSError, urllib.error.URLError) as error:
                print(f"{site.site_url} {language}: failed: {error}", file=sys.stderr)
                failures += 1
            else:
                print(f"{site.site_url} {language}: uploaded")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

"""Update just the recently pushed public projects in the project list."""
import html
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen


LIMIT = 5
EXCLUDE = {".github"}
START = "<!-- projects:start -->"
END = "<!-- projects:end -->"
CATALOG = Path(__file__).resolve().parents[2] / "PROJECTS.md"


def list_projects(owner, token):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-projects"}
    if token:
        headers["Authorization"] = "Bearer " + token
    page = 1
    while True:
        url = (f"https://api.github.com/users/{owner}/repos"
               f"?type=owner&sort=pushed&direction=desc&per_page=100&page={page}")
        with urlopen(Request(url, headers=headers), timeout=25) as response:
            items = json.load(response)
        if not isinstance(items, list):
            raise ValueError("Unexpected response from the repositories API")
        yield from items
        if len(items) < 100:
            return
        page += 1


def recent(owner, items):
    selected = {}
    for item in items:
        name = item["name"]
        if (item.get("private") is not False or item.get("visibility") != "public"
                or item["fork"] or item["archived"] or item["disabled"]
                or not item["pushed_at"] or name.casefold() == owner.casefold()
                or name.casefold() in EXCLUDE or not re.fullmatch(r"[A-Za-z0-9_.-]+", name)
                or item["full_name"].casefold() != f"{owner}/{name}".casefold()):
            continue
        selected[name] = item
        if len(selected) == LIMIT:
            break
    return list(selected.values())


def projects_block(items):
    if not items:
        return ""
    lines = ["### Recent projects", "",
             "| Project | Language | Stars | Last push (UTC) |",
             "| :--- | :--- | ---: | :--- |"]
    for item in items:
        name = item["name"].replace("_", r"\_")
        url = "https://github.com/" + item["full_name"]
        language = html.escape(item["language"] or "—").replace("|", "&#124;")
        stars = int(item["stargazers_count"])
        date = item["pushed_at"][:10]
        lines.append(f"| [{name}]({url}) | {language} | ★ {stars:,} | {date} |")
    return "\n".join(lines)


def refresh(text, items):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(END) < text.index(START):
        raise ValueError("Keep one intact pair of project markers in PROJECTS.md")
    before = text.partition(START)[0]
    after = text.partition(END)[2]
    return before + START + "\n" + projects_block(items) + "\n" + END + after


def main():
    owner, repo = os.environ.get("GITHUB_REPOSITORY", "Arist0is/Arist0is").split("/")
    if owner.casefold() != repo.casefold() or not re.fullmatch("[A-Za-z0-9-]+", owner):
        raise ValueError("Run this in the account's profile repository")
    text = CATALOG.read_text(encoding="utf-8")
    items = recent(owner, list_projects(owner, os.getenv("GITHUB_TOKEN")))
    output = refresh(text, items)
    if output != text:
        CATALOG.write_text(output, encoding="utf-8", newline="\n")
    print(f"Public projects displayed: {len(items)}. Changed: {output != text}.")


if __name__ == "__main__":
    main()

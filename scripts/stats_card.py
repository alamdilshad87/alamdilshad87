"""Draw the GitHub stats card for the profile README.

Usage: GITHUB_TOKEN=... python scripts/stats_card.py stats.svg
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

LOGIN = "alamdilshad87"
IST = timezone(timedelta(hours=5, minutes=30))

KINDS = {
    "commits": ("totalCommitContributions", "commitContributionsByRepository"),
    "issues": ("totalIssueContributions", "issueContributionsByRepository"),
    "reviews": ("totalPullRequestReviewContributions", "pullRequestReviewContributionsByRepository"),
}
PERIODS = ("today", "month", "year")
PULLS = {"PRs opened": ("Opened", "created"), "PRs merged": ("Merged", "merged")}
ROWS = ("commits", *PULLS, "issues", "reviews")

FIELDS = "\n".join(
    f"{total} {repos}(maxRepositories: 100) "
    "{ repository { owner { login } } contributions { totalCount } }"
    for total, repos in KINDS.values()
)
QUERY = f"""
query($day: DateTime!, $month: DateTime!) {{
  user(login: "{LOGIN}") {{
    today: contributionsCollection(from: $day) {{ ...counts }}
    month: contributionsCollection(from: $month) {{ ...counts }}
    year: contributionsCollection {{ ...counts }}
  }}
  opened: search(type: ISSUE, query: "is:pr is:public author:{LOGIN}") {{ issueCount }}
  merged: search(type: ISSUE, query: "is:pr is:public is:merged author:{LOGIN}") {{ issueCount }}
  othersOpened: search(type: ISSUE, query: "is:pr is:public author:{LOGIN} -user:{LOGIN}") {{ issueCount }}
  othersMerged: search(type: ISSUE, query: "is:pr is:public is:merged author:{LOGIN} -user:{LOGIN}") {{ issueCount }}
  %s
}}
fragment counts on ContributionsCollection {{
  restrictedContributionsCount
  {FIELDS}
}}
"""


def period_starts(now):
    """Return the start of the day and of the month in India, as ISO strings."""
    day = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    return day.isoformat(), day.replace(day=1).isoformat()


def pull_searches(now):
    """Return the query lines that count opened and merged pull requests per period."""
    day, month = period_starts(now)
    year = (datetime.fromisoformat(day) - timedelta(days=365)).isoformat()
    return "\n".join(
        f'{name}{state}{side}: search(type: ISSUE, query: "is:pr is:public author:{LOGIN} '
        f'{field}:>={start} {owner}") {{ issueCount }}'
        for state, field in PULLS.values()
        for name, start in zip(PERIODS, (day, month, year))
        for side, owner in (("Own", f"user:{LOGIN}"), ("Others", f"-user:{LOGIN}"))
    )


def check(body):
    if body.get("errors") or not body.get("data"):
        raise RuntimeError(f"GitHub API error: {body.get('errors')}")
    return body["data"]


def fetch(token, now):
    day, month = period_starts(now)
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY % pull_searches(now), "variables": {"day": day, "month": month}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "stats-card"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return check(json.load(response))


def split(period):
    """Return {kind: (count in own repos, count in other people's repos)}."""
    result = {}
    for kind, (total, repos) in KINDS.items():
        own = sum(
            entry["contributions"]["totalCount"]
            for entry in period[repos]
            if entry["repository"]["owner"]["login"].lower() == LOGIN
        )
        result[kind] = (own, period[total] - own)
    return result


def text(x, y, value, fill="#8b949e", size=13, anchor="start", bold=False):
    weight = ";font-weight:700" if bold else ""
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{fill}" '
        f'style="font-size:{size}px{weight}">{value}</text>'
    )


def render(data, now):
    counts = {name: split(data["user"][name]) for name in PERIODS}
    for name in PERIODS:
        for kind, (state, _) in PULLS.items():
            counts[name][kind] = tuple(data[name + state + side]["issueCount"] for side in ("Own", "Others"))
    updated = now.astimezone(IST).strftime("%d %b %Y, %H:%M IST")
    groups = (
        ("my repos", "#a78bfa", (360, 460, 570)),
        ("other people's repos", "#3fb950", (730, 830, 940)),
    )

    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="358" viewBox="0 0 1000 358" '
        'role="img" aria-label="GitHub activity today, this month and over the past year">',
        "<style>text{font-family:ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, "
        "'Liberation Mono', monospace}</style>",
        '<rect x="0.5" y="0.5" width="999" height="357" rx="12" fill="#0d1117" stroke="#30363d"/>',
        '<path d="M1 38H999" stroke="#30363d"/>',
        '<circle cx="24" cy="19" r="6" fill="#ff5f57"/><circle cx="44" cy="19" r="6" fill="#febc2e"/>'
        '<circle cx="64" cy="19" r="6" fill="#28c840"/>',
        text(500, 24, "dilshad@github: ~ $ stats", anchor="middle"),
    ]

    for side, (title, color, columns) in enumerate(groups):
        parts.append(text(columns[0] - 60, 68, title, color, 14, bold=True))
        for name, label, x in zip(PERIODS, ("today", "month", "year"), columns):
            parts.append(text(x, 92, label, "#6e7681", 12, "end"))
            for row, kind in enumerate(ROWS):
                value = counts[name][kind][side]
                fill = "#e6edf3" if value else "#484f58"
                parts.append(text(x, 122 + row * 28, f"{value:,}", fill, 15, "end", bool(value)))
    for row, kind in enumerate(ROWS):
        parts.append(text(40, 122 + row * 28, kind, size=14))

    parts.append('<path d="M40 252H960" stroke="#21262d"/>')
    parts.append(text(40, 278, "private work", size=14))
    for name, x in zip(PERIODS, groups[0][2]):
        value = data["user"][name]["restrictedContributionsCount"]
        parts.append(text(x, 278, f"{value:,}", "#f0883e", 15, "end", True))
    parts.append(text(670, 278, "all kinds, counted together", "#6e7681", 12))
    parts.append('<path d="M40 296H960" stroke="#21262d"/>')

    total = {key: f"{data[key]['issueCount']:,}" for key in ("opened", "merged", "othersOpened", "othersMerged")}
    parts.append(text(
        40, 324,
        f"all time: {total['opened']} PRs opened · {total['merged']} merged",
        "#e6edf3",
    ))
    parts.append(text(
        960, 324,
        f"other people's repos: {total['othersOpened']} opened · {total['othersMerged']} merged",
        "#3fb950", anchor="end",
    ))
    parts.append(text(40, 345, f"year = past 12 months · updated {updated}", "#6e7681", 11))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    now = datetime.now(timezone.utc)
    svg = render(fetch(os.environ["GITHUB_TOKEN"], now), now)
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as file:
        file.write(svg)


if __name__ == "__main__":
    main()

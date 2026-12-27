import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import stats_card


def by_repo(**counts):
    return [
        {"repository": {"owner": {"login": owner}}, "contributions": {"totalCount": n}}
        for owner, n in counts.items()
    ]


def period(commits=0, own_commits=0, private=0):
    return {
        "totalCommitContributions": commits,
        "totalIssueContributions": 0,
        "totalPullRequestReviewContributions": 0,
        "restrictedContributionsCount": private,
        "commitContributionsByRepository": by_repo(alamdilshad87=own_commits, someone=1),
        "issueContributionsByRepository": [],
        "pullRequestReviewContributionsByRepository": [],
    }


def response():
    return {
        "user": {
            "today": period(3, 2, 5),
            "month": period(119, 94, 384),
            "year": period(1530, 497, 628),
        },
        "opened": {"issueCount": 66},
        "merged": {"issueCount": 55},
        "othersOpened": {"issueCount": 40},
        "othersMerged": {"issueCount": 28},
        "todayOpenedOwn": {"issueCount": 0},
        "todayOpenedOthers": {"issueCount": 0},
        "monthOpenedOwn": {"issueCount": 0},
        "monthOpenedOthers": {"issueCount": 31},
        "yearOpenedOwn": {"issueCount": 12},
        "yearOpenedOthers": {"issueCount": 33},
        "todayMergedOwn": {"issueCount": 0},
        "todayMergedOthers": {"issueCount": 0},
        "monthMergedOwn": {"issueCount": 0},
        "monthMergedOthers": {"issueCount": 21},
        "yearMergedOwn": {"issueCount": 0},
        "yearMergedOthers": {"issueCount": 22},
    }


class PeriodStarts(unittest.TestCase):
    def test_day_changes_at_midnight_in_india(self):
        before = datetime(2026, 12, 31, 18, 29, tzinfo=timezone.utc)
        after = datetime(2026, 12, 31, 18, 30, tzinfo=timezone.utc)
        self.assertEqual(
            stats_card.period_starts(before),
            ("2026-12-31T00:00:00+05:30", "2026-12-01T00:00:00+05:30"),
        )
        self.assertEqual(
            stats_card.period_starts(after),
            ("2027-01-01T00:00:00+05:30", "2027-01-01T00:00:00+05:30"),
        )


class PullSearches(unittest.TestCase):
    def test_searches_each_period_and_side(self):
        now = datetime(2026, 12, 27, 20, 26, tzinfo=timezone.utc)
        lines = stats_card.pull_searches(now).splitlines()
        self.assertEqual(len(lines), 12)
        self.assertIn("created:>=2026-12-28T00:00:00+05:30 user:alamdilshad87", lines[0])
        self.assertIn("merged:>=2026-12-28T00:00:00+05:30 user:alamdilshad87", lines[6])
        self.assertIn("merged:>=2026-12-01T00:00:00+05:30 -user:alamdilshad87", lines[9])
        self.assertIn("merged:>=2025-12-28T00:00:00+05:30 user:alamdilshad87", lines[10])


class Split(unittest.TestCase):
    def test_splits_own_and_other_repos(self):
        self.assertEqual(stats_card.split(period(119, 94))["commits"], (94, 25))

    def test_owner_match_ignores_case(self):
        data = period(4)
        data["commitContributionsByRepository"] = by_repo(AlamDilshad87=4)
        self.assertEqual(stats_card.split(data)["commits"], (4, 0))


class Render(unittest.TestCase):
    def setUp(self):
        now = datetime(2026, 12, 27, 20, 26, tzinfo=timezone.utc)
        self.svg = stats_card.render(response(), now)

    def test_is_valid_svg_with_the_numbers(self):
        text = [t.strip() for t in ET.fromstring(self.svg).itertext()]
        for value in ("94", "25", "384", "1,033", "PRs opened", "31", "33", "PRs merged", "21", "22"):
            self.assertIn(value, text)

    def test_shows_india_time(self):
        self.assertIn("28 Dec 2026, 01:56 IST", self.svg)

    def test_shows_all_time_pull_requests(self):
        self.assertIn("66 PRs opened", self.svg)
        self.assertIn("40 opened", self.svg)
        self.assertIn("28 merged", self.svg)


class Errors(unittest.TestCase):
    def test_api_errors_stop_the_run(self):
        with self.assertRaises(RuntimeError):
            stats_card.check({"data": None, "errors": [{"message": "rate limited"}]})


if __name__ == "__main__":
    unittest.main()

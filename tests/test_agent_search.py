"""The read-only agent must never dispatch model output to a command runner."""

import json
import sys
import time
from types import SimpleNamespace

import pytest

from swelist import agent

PLAN = {"role": "internship", "timeframe": "lastday"}


@pytest.mark.parametrize(
    "plan",
    [
        None,
        [],
        {},
        {"command": "swelist run --role internship"},
        {**PLAN, "command": "swelist tracker list"},
        {**PLAN, "role": "newgrad"},
        {**PLAN, "timeframe": "lastmonth"},
    ],
)
def test_reject_unexpected_plan_before_fetching(mocker, plan):
    fetch = mocker.patch("swelist.main.listings")
    with pytest.raises(ValueError, match="internship search"):
        agent.search(plan)
    fetch.assert_not_called()


def test_agent_uses_public_feed_and_returns_only_requested_fields(mocker, monkeypatch, capsys):
    client = mocker.Mock()
    client.responses.create.return_value.output_text = json.dumps(PLAN)
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=lambda: client))
    now = time.time()
    row = {
        "date_posted": now,
        "company_name": "Example",
        "title": "Intern",
        "locations": ["Remote", "New York"],
        "url": "https://example.com/job",
        "description": "Extra field",
    }
    fetch = mocker.patch(
        "swelist.main.listings",
        return_value=[
            row,
            {**row, "locations": [], "location": "Boston"},
            {**row, "active": False},
            {**row, "is_visible": False},
            {**row, "date_posted": now - 90000},
        ],
    )
    agent.main()
    fetch.assert_called_once_with("internship")
    expected = {"company": "Example", "title": "Intern", "location": "Remote", "link": row["url"]}
    assert json.loads(capsys.readouterr().out) == [expected, {**expected, "location": "Boston"}]

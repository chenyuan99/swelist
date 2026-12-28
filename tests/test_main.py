import json
import time
import urllib.request

import pytest
from typer.testing import CliRunner

from swelist.main import app, filter_by_location, get_internship_count, get_newgrad_count, print_welcome_message

runner = CliRunner()


def _mock_feed(mocker, rows):
    response = mocker.patch("urllib.request.urlopen").return_value
    response.read.return_value = json.dumps(rows).encode()


def test_location_filters_preserve_order_and_match_each_posting_once():
    postings = [
        {"locations": ["San Francisco, CA", "Remote"]},
        {"locations": ["Cambridge, MA"]},
        {},
        {"locations": ["Oakland, CA"]},
        {"locations": ["New York, NY"]},
    ]
    assert filter_by_location(postings, "ca, REMOTE, new york") == [postings[0], postings[3], postings[4]]
    assert filter_by_location(postings, "ALL") == postings
    assert filter_by_location(postings, "Boston") == []


def test_feed_counts_only_handle_expected_failures(mocker):
    fetch = mocker.patch("swelist.main.listings", side_effect=ValueError("Malformed feed"))
    assert get_newgrad_count() == 0
    fetch.side_effect = RuntimeError("Unexpected failure")
    with pytest.raises(RuntimeError, match="Unexpected failure"):
        get_internship_count()


@pytest.mark.parametrize(
    "location, message", [("all", "No postings found in"), ("Seattle", "No postings found for location 'Seattle'")]
)
def test_no_matches(mocker, location, message):
    mocker.patch("swelist.main.listings", return_value=[])
    result = runner.invoke(app, ["run", "--location", location])
    assert result.exit_code == 0
    assert message in result.stdout


def test_get_internship_count(mocker, mock_internship_data):
    _mock_feed(mocker, mock_internship_data)

    count = get_internship_count()
    assert count == 2


def test_get_newgrad_count(mocker, mock_newgrad_data):
    _mock_feed(mocker, mock_newgrad_data)

    count = get_newgrad_count()
    assert count == 2


def test_run_internship_default(mocker, mock_internship_data):
    _mock_feed(mocker, mock_internship_data)

    result = runner.invoke(app, ["run"])
    assert result.exit_code == 0
    assert "Test Company 1" in result.stdout
    assert "Test Company 2" not in result.stdout  # Should not show 7-day old posting in default view


def test_run_newgrad_lastmonth(mocker, mock_newgrad_data):
    _mock_feed(mocker, mock_newgrad_data)

    result = runner.invoke(app, ["run", "--role", "newgrad", "--timeframe", "lastmonth"])
    assert result.exit_code == 0
    assert "Test Company 3" in result.stdout
    assert "Test Company 4" in result.stdout


def test_run_internship_lastweek(mocker, mock_internship_data):
    _mock_feed(mocker, mock_internship_data)

    result = runner.invoke(app, ["run", "--timeframe", "lastweek"])
    assert result.exit_code == 0
    assert "Test Company 1" in result.stdout
    assert "Test Company 2" in result.stdout


def test_api_error(mocker):
    mocker.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("Test error"))

    count = get_internship_count()
    assert count == 0  # Should handle error gracefully


def test_run_with_locations(mocker):
    mock_data = [
        {
            "company_name": "Test Company",
            "title": "Software Engineer",
            "location": "New York, NY",
            "locations": ["New York, NY", "Remote"],
            "url": "https://example.com/job",
            "date_posted": time.time() - 3600,
        }
    ]
    _mock_feed(mocker, mock_data)

    result = runner.invoke(app, ["run"])
    assert result.exit_code == 0
    assert "Location: New York, NY" in result.stdout
    assert "locations: ['New York, NY', 'Remote']" in result.stdout


BRAND_LINE = "Swelist · From the makers of OfferPlus"


def test_branding_line_is_left_out_of_piped_output(mocker):
    mocker.patch("swelist.main.listings", return_value=[])
    result = runner.invoke(app, ["run"])
    assert result.exit_code == 0
    assert "Welcome to swelist.com" in result.output
    assert BRAND_LINE not in result.output


def test_branding_line_shows_in_an_interactive_terminal(mocker, capsys):
    mocker.patch("swelist.main.listings", return_value=[])
    mocker.patch("sys.stdout.isatty", return_value=True)
    print_welcome_message()
    assert BRAND_LINE in capsys.readouterr().out

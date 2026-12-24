import json
import time

import pytest
from typer.testing import CliRunner

from swelist.main import app
from swelist.offerplus import HOST, PATH

runner = CliRunner()
KEY = "op_synthetic"
ID = "bca36ad0-dab8-4acd-b481-5abf220a9257"
SELECTION = "newgrad:" + ID
ITEM = {
    "id": ID,
    "title": "Engineer",
    "company_name": "Example",
    "url": "https://example.test/job/4",
    "date_posted": time.time(),
    "active": True,
    "is_visible": True,
    "description": "not part of the request",
}


@pytest.fixture
def client(mocker, monkeypatch):
    monkeypatch.setenv("OFFERPLUS_API_KEY", KEY)
    feed = mocker.patch("urllib.request.urlopen")
    feed.return_value.read.return_value = json.dumps([ITEM]).encode()
    host = mocker.patch("http.client.HTTPSConnection")
    response = host.return_value.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps({"id": ID}).encode()
    return host, feed


def test_run_then_save(client):
    host, feed = client
    result = runner.invoke(app, ["run", "--role", "newgrad"])
    assert result.exit_code == 0
    assert "swelist save " + SELECTION in result.stdout
    host.assert_not_called()
    saved = runner.invoke(app, ["save", SELECTION])
    assert saved.exit_code == 0
    assert "savedJobId=" + ID in saved.stdout
    assert KEY not in saved.output
    assert "New-Grad-Positions" in feed.call_args.args[0]
    assert KEY not in str(feed.call_args_list)
    host.assert_called_once_with(HOST, timeout=15)
    method, path, body, headers = host.return_value.request.call_args.args
    assert (method, path) == ("POST", PATH)
    assert headers["User-Agent"] == "swelist"
    assert headers["Authorization"] == "Bearer " + KEY
    assert json.loads(body) == {"company": "Example", "title": "Engineer", "link": ITEM["url"]}


@pytest.mark.parametrize(
    "change",
    [
        {"id": "different"},
        {"active": False},
        {"is_visible": False},
        {"url": "http://example.test"},
        {"title": ""},
        {"url": "https://user@example.test/"},
    ],
)
def test_invalid_selection_never_posts(client, change):
    host, feed = client
    feed.return_value.read.return_value = json.dumps([{**ITEM, **change}]).encode()
    assert runner.invoke(app, ["save", SELECTION]).exit_code != 0
    host.assert_not_called()


def test_missing_key(client, monkeypatch):
    host, feed = client
    monkeypatch.delenv("OFFERPLUS_API_KEY")
    result = runner.invoke(app, ["save", SELECTION])
    assert result.exit_code != 0
    assert "OFFERPLUS_API_KEY" in result.output
    feed.assert_not_called()
    host.assert_not_called()


@pytest.mark.parametrize("status", [302, 401, 500])
def test_no_redirect_or_token_leak(client, status):
    host, _ = client
    host.return_value.getresponse.return_value.status = status
    result = runner.invoke(app, ["save", "internship:" + ID])
    assert result.exit_code != 0
    assert KEY not in result.output
    assert "savedJobId=" not in result.output
    assert host.call_count == 1
    host.return_value.close.assert_called_once()


def test_current_internship_feed_and_terms(client):
    host, feed = client
    feed.return_value.read.return_value = json.dumps([{**ITEM, "terms": ["Summer 2027"]}]).encode()
    result = runner.invoke(app, ["run", "--role", "internship"])
    assert result.exit_code == 0
    assert "Terms: Summer 2027" in result.output
    assert "swelist save internship:" + ID in result.output
    assert "Summer2027-Internships" in feed.call_args.args[0]
    host.assert_not_called()


def test_version_without_feed_or_key(client):
    host, feed = client
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "swelist 0.1.11" in result.output
    host.assert_not_called()
    feed.assert_not_called()

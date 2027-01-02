import http.client
import re
import sys
import time
from datetime import datetime
from enum import Enum

import typer
from rich import print

from swelist.jobgpt import jobgpt_app
from swelist.offerplus import available, listings, save
from swelist.profile_cli import profile_app
from swelist.resume import resume_app
from swelist.tracker import tracker_app

try:
    from typing import Annotated
except ImportError:  # Python 3.7 and 3.8
    from typing_extensions import Annotated


class Role(str, Enum):
    internship = "internship"
    newgrad = "newgrad"


class TimeFilter(str, Enum):
    lastday = "lastday"
    lastweek = "lastweek"
    lastmonth = "lastmonth"


app = typer.Typer()
app.command()(save)

app.add_typer(jobgpt_app, name="jobgpt")
app.add_typer(tracker_app, name="tracker")
app.add_typer(resume_app, name="resume")
app.add_typer(profile_app, name="profile")

__version__ = "0.1.13"


@app.callback(invoke_without_command=True, no_args_is_help=True)
def main(version: Annotated[bool, typer.Option("--version", is_eager=True)] = False):
    """Search for roles, save jobs and manage your local application tracker."""
    if version:
        typer.echo(f"swelist {__version__}")
        raise typer.Exit()


def _listing_count(role: Role) -> int:
    """The welcome banner can still load if one feed is unavailable or malformed."""
    try:
        return len(listings(role.value))
    except (OSError, http.client.HTTPException, ValueError):
        return 0


def get_internship_count():
    return _listing_count(Role.internship)


def get_newgrad_count():
    return _listing_count(Role.newgrad)


def _matches_location(place: str, queries: "list[str]") -> bool:
    # State codes match the suffix. Other filters match part of a city or country.
    place = place.lower()
    return any(place.endswith(query) if len(query) == 2 else query in place for query in queries)


def filter_by_location(postings, location):
    """Keep each posting once if any listed location matches any requested place."""
    if location.lower() == "all":
        return postings

    queries = [part.strip().lower() for part in location.split(",")]
    return [job for job in postings if any(_matches_location(place, queries) for place in job.get("locations", []))]


def print_welcome_message():
    current_time = datetime.now().strftime("%c")
    internship_count = get_internship_count()
    newgrad_count = get_newgrad_count()

    print("[bold]Welcome to swelist.com[/bold]")
    if sys.stdout.isatty():
        # Branding is for people only. Scripts and agents parse piped output.
        print("Swelist · From the makers of OfferPlus")
    print(f"Last updated: {current_time}")
    print(f"Found {internship_count} tech internships from Summer2027-Internships")
    print(f"Found {newgrad_count} new-grad tech jobs from New-Grad-Positions")
    print("Sign-up below to receive updates when new internships/jobs are added")


def recent_listings(role: Role, timeframe: TimeFilter) -> list:
    """Read public listings for one of the CLI's supported time windows."""
    data = listings(role.value)
    days = {TimeFilter.lastday: 1, TimeFilter.lastweek: 7, TimeFilter.lastmonth: 30}
    threshold = days[timeframe] * 86400
    now = time.time()
    return [row for row in data if available(row) and abs(row["date_posted"] - now) < threshold]


def _print_posting(posting: dict, role: Role) -> None:
    typer.echo(f"\nCompany: {posting['company_name']}")
    typer.echo(f"Title: {posting['title']}")
    if posting.get("terms"):
        typer.echo("Terms: " + ", ".join(posting["terms"]))
    if posting.get("location"):
        typer.echo(f"Location: {posting['location']}")
    if posting.get("locations"):
        typer.echo(f"locations: {posting['locations']}")
    typer.echo(f"Link: {posting['url']}")
    if re.fullmatch(r"[a-zA-Z0-9_-]+", str(posting.get("id") or "")):
        typer.echo(f"Save: swelist save {role.value}:{posting['id']}")


@app.command()
def run(
    role: Annotated[Role, typer.Option(help="Role type: internship or newgrad")] = Role.internship,
    timeframe: Annotated[TimeFilter, typer.Option(help="Timeframe filter")] = TimeFilter.lastday,
    location: Annotated[str, typer.Option(help="Location filter")] = "all",
):
    """A CLI tool for job seekers to find internships and new-grad positions"""
    # Windows pipes can default to a code page that loses non-English job details.
    if sys.platform == "win32" and not sys.stdout.isatty() and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print_welcome_message()

    postings = filter_by_location(recent_listings(role, timeframe), location)
    if not postings:
        where = "" if location.lower() == "all" else f" for location '{location}'"
        print(f"No postings found{where} in {timeframe}")
        return

    print(f"\nFound {len(postings)} postings for location '{location}' in {timeframe}")
    for posting in postings:
        _print_posting(posting, role)


if __name__ == "__main__":
    app()

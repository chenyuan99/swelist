import time
import sys
import re
from datetime import datetime
import typer
from typing import Annotated
from rich import print
from enum import Enum
from swelist.offerplus import available, listings, save

class Role(str, Enum):
    internship = "internship"
    newgrad = "newgrad"

class TimeFilter(str, Enum):
    lastday = "lastday"
    lastweek = "lastweek"
    lastmonth = "lastmonth"

app = typer.Typer()
app.command()(save)

from swelist.jobgpt import jobgpt_app
from swelist.tracker import tracker_app
from swelist.profile_cli import profile_app
app.add_typer(jobgpt_app, name="jobgpt")
app.add_typer(tracker_app, name="tracker")
app.add_typer(profile_app, name="profile")

__version__ = "0.1.11"


@app.callback(invoke_without_command=True, no_args_is_help=True)
def main(version: Annotated[bool, typer.Option("--version", is_eager=True)] = False):
    """Search for roles, save jobs and manage your local application tracker."""
    if version:
        typer.echo(f"swelist {__version__}")
        raise typer.Exit()


def get_internship_count():
    try:
        return len(listings("internship"))
    except:
        return 0

def get_newgrad_count():
    try:
        return len(listings("newgrad"))
    except:
        return 0

# Function to filter by location
def filter_by_location(postings, location):
    """Filter job postings by location."""
    if location.lower() == "all":
        return postings

    filtered = []
    # Split input by comma, strip whitespace, lowercase
    user_locations = [loc.strip().lower() for loc in location.split(",")]

    for job in postings:
        job_locations = [job_location.lower() for job_location in job.get("locations", [])]

        user_locations = [loc.strip().lower() for loc in location.split(",")]
        filtered = []

    for job in postings:
        job_locations = [l.lower() for l in job.get("locations", [])]

        for user_loc in user_locations:
            for loc_norm in job_locations:
                if len(user_loc) == 2:  # treat as state code
                    if loc_norm.endswith(user_loc):
                        filtered.append(job)
                        break  # no need to check other job locations
                else:  # city or country
                    if user_loc in loc_norm:
                        filtered.append(job)
                        break
            else:
                continue
            break  # job already matched one of the user locations

    return filtered

def print_welcome_message():
    current_time = datetime.now().strftime("%c")
    internship_count = get_internship_count()
    newgrad_count = get_newgrad_count()
    
    print("[bold]Welcome to swelist.com[/bold]")
    print(f"Last updated: {current_time}")
    print(f"Found {internship_count} tech internships from Summer2027-Internships")
    print(f"Found {newgrad_count} new-grad tech jobs from New-Grad-Positions")
    print("Sign-up below to receive updates when new internships/jobs are added")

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
    
    data = listings(role.value)

    # Filter for recent postings based on timeframe
    current_time = time.time()
    time_threshold = 60 * 60 * 24  # 24 hours in seconds

    if timeframe == TimeFilter.lastweek:
        time_threshold = 60 * 60 * 24 * 7  # 7 days in seconds
    elif timeframe == TimeFilter.lastmonth:
        time_threshold = 60 * 60 * 24 * 30  # 30 days in seconds

    
    recent_postings = [x for x in data if available(x) and abs(x['date_posted']-current_time) < time_threshold]

    # Filter by locations
    location_based_postings = filter_by_location(recent_postings, location)
    
    if not location_based_postings:
        if location.lower() == "all":
            # No jobs in the selected timeframe at all
            print(f"No postings found in {timeframe}")
        else:
            # No jobs matched both location & timeframe
            print(f"No postings found for location '{location}' in {timeframe}")
        return

    print(f"\nFound {len(location_based_postings)} postings for location '{location}' in {timeframe}")

    for posting in location_based_postings:
        typer.echo(f"\nCompany: {posting['company_name']}")
        typer.echo(f"Title: {posting['title']}")
        if posting.get('terms'):
            typer.echo("Terms: " + ", ".join(posting["terms"]))
        if posting.get('location'):
            typer.echo(f"Location: {posting['location']}")
        if posting.get('locations'):
            typer.echo(f"locations: {posting['locations']}")
        typer.echo(f"Link: {posting['url']}")
        if re.fullmatch(r"[a-zA-Z0-9_-]+", str(posting.get("id") or "")):
            typer.echo(f"Save: swelist save {role.value}:{posting['id']}")


if __name__ == "__main__":
    app()

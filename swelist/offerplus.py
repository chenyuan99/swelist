"""Explicit, one-listing transfers. Browsing never calls OfferPlus."""

import http.client
import json
import os
import urllib.request
from urllib.parse import urlsplit
from uuid import UUID

import typer

FEEDS = {
    "internship": "https://raw.githubusercontent.com/SimplifyJobs/Summer2025-Internships/refs/heads/dev/.github/scripts/listings.json",
    "newgrad": "https://raw.githubusercontent.com/SimplifyJobs/New-Grad-Positions/refs/heads/dev/.github/scripts/listings.json",
}
HOST = "lwexhbimtxpndhsidogl.supabase.co"
PATH = "/functions/v1/agent-api/saved-jobs"


def listings(role: str) -> list:
    response = urllib.request.urlopen(FEEDS[role], timeout=20)
    try:
        rows = json.load(response)
    finally:
        response.close()
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Unexpected feed")
    return rows


def available(row: dict) -> bool:
    return row.get("active", True) is True and row.get("is_visible", True) is True


def selected_job(selection: str) -> dict:
    role, _, identifier = selection.partition(":")
    if role not in FEEDS or not identifier:
        raise typer.BadParameter("Use the full role:ID printed by swelist run.")
    try:
        matches = [r for r in listings(role) if r.get("id") == identifier]
    except (OSError, ValueError, http.client.HTTPException):
        raise typer.BadParameter("Could not refresh the public listings. Try again.") from None
    if len(matches) != 1 or not available(matches[0]):
        raise typer.BadParameter("Listing unavailable or ambiguous. Run the search again.")
    row = matches[0]
    job = {"link": row.get("url"), "company": row.get("company_name"), "title": row.get("title")}
    if not all(isinstance(v, str) and v.strip() for v in job.values()):
        raise typer.BadParameter("Listing is missing required details.")
    try:
        url = urlsplit(job["link"])
        if url.scheme != "https" or not url.hostname or url.username is not None or url.fragment:
            raise ValueError
    except ValueError:
        raise typer.BadParameter("A valid HTTPS listing link is required.") from None
    return job


def send_job(job: dict, key: str) -> str:
    # Fixed HTTPS host. No redirects or credentials on upstream feed requests.
    conn = http.client.HTTPSConnection(HOST, timeout=15)
    try:
        conn.request(
            "POST",
            PATH,
            json.dumps(job),
            {
                "User-Agent": "swelist",
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
            },
        )
        response = conn.getresponse()
        if response.status in (401, 403):
            raise typer.BadParameter("Check OFFERPLUS_API_KEY in OfferPlus Profile.")
        if response.status not in (200, 201):
            raise ValueError
        return str(UUID(json.load(response)["id"]))
    finally:
        conn.close()


def save(selection: str):
    """Bookmark one role:ID in OfferPlus Saved Jobs without applying."""
    key = os.getenv("OFFERPLUS_API_KEY", "").strip()
    if not key.startswith("op_") or not key.isprintable():
        raise typer.BadParameter("Set OFFERPLUS_API_KEY from Profile > Agent API Keys.")
    job = selected_job(selection)
    try:
        bookmark = send_job(job, key)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, http.client.HTTPException):
        typer.echo("Could not confirm the save. Check Saved Jobs or retry the same ID.", err=True)
        raise typer.Exit(code=1) from None
    typer.echo("Saved in OfferPlus: https://www.offerplus.io/saved-jobs")
    typer.echo("Tailor resume: https://www.offerplus.io/resumegpt?savedJobId=" + bookmark)

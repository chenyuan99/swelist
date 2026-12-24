"""Read-only internship search example. Run with python -m swelist.agent."""

import json

from swelist.main import Role, TimeFilter, recent_listings


def search(plan: dict) -> list:
    """Only the requested search is permitted, regardless of the model's response."""
    if plan != {"role": Role.internship.value, "timeframe": TimeFilter.lastday.value}:
        raise ValueError("Expected a last-day internship search")

    rows = recent_listings(Role.internship, TimeFilter.lastday)
    return [
        {
            "company": row["company_name"],
            "title": row["title"],
            "location": next(iter(row.get("locations") or []), row.get("location") or ""),
            "link": row["url"],
        }
        for row in rows
    ]


def main():
    from openai import OpenAI

    response = OpenAI().responses.create(
        model="gpt-4.1-mini",
        input=(
            "List internship postings from the last day. Return only a JSON object "
            "with role (internship or newgrad) and timeframe (lastday, lastweek or lastmonth)."
        ),
    )
    jobs = search(json.loads(response.output_text))
    print(json.dumps(jobs[:5], indent=2))


if __name__ == "__main__":
    main()

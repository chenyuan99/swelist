import os
from typing import Optional

import typer
from rich import print
from rich.markdown import Markdown
from rich.panel import Panel

try:
    from typing import Annotated
except ImportError:  # Python 3.7 and 3.8
    from typing_extensions import Annotated


jobgpt_app = typer.Typer(
    name="jobgpt",
    help="AI writing assistant for job applications.",
    no_args_is_help=True,
)

_RESUME_LIMIT = 2_000

_SYSTEM_PROMPTS = {
    "why_company": (
        "You are an expert career coach helping candidates craft compelling, authentic answers "
        "to the 'Why do you want to work at [Company]?' interview question. "
        "Write in first person. Be specific, enthusiastic, and concise (2-3 paragraphs). "
        "Ground the answer in the candidate's actual background."
    ),
    "behavioral": (
        "You are an expert career coach helping candidates answer behavioral interview questions "
        "using the STAR method (Situation, Task, Action, Result). "
        "Write in first person. Be concrete and quantify results where possible. "
        "Keep the answer under 400 words."
    ),
    "general": (
        "You are an expert career coach and job application strategist. Provide clear, actionable, and tailored advice."
    ),
}

_USER_TEMPLATES = {
    "why_company": (
        "Company: {company}\n\n"
        "My background: {background}\n\n"
        "Write a compelling answer to 'Why do you want to work at {company}?' "
        "that connects my background to what this company is known for."
    ),
    "behavioral": ("Behavioral question: {question}\n\n{resume_section}Write a strong STAR-method answer for this question."),
    "general": "{prompt}",
}


def _call_openai(system: str, user: str, model: str) -> str:
    try:
        from openai import OpenAI, OpenAIError
    except ImportError:
        typer.echo("Install JobGPT with pip install 'swelist[ai]'.", err=True)
        raise typer.Exit(1) from None

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        typer.echo("Set OPENAI_API_KEY before running JobGPT.", err=True)
        raise typer.Exit(1)

    try:
        with OpenAI(api_key=api_key) as client:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                max_tokens=600,
            )
    except OpenAIError:
        typer.echo("OpenAI request failed. Check your API key, model and connection.", err=True)
        raise typer.Exit(1) from None

    content = response.choices[0].message.content if response.choices else None
    if not content or not content.strip():
        typer.echo("OpenAI returned no answer. Try rephrasing the question.", err=True)
        raise typer.Exit(1)
    return content.strip()


def _render(title: str, content: str, copy: bool) -> None:
    print(Panel(Markdown(content), title=f"[bold]{title}[/bold]", border_style="cyan"))
    if not copy:
        return

    try:
        import pyperclip
    except ImportError:
        typer.echo("Install 'swelist[ai]' to enable clipboard support.", err=True)
        return

    try:
        pyperclip.copy(content)
    except (pyperclip.PyperclipException, OSError):
        typer.echo("Could not copy the answer. Check your system clipboard.", err=True)
    else:
        typer.echo("Copied to clipboard.")


@jobgpt_app.command("why-company")
def why_company(
    company: Annotated[str, typer.Argument(help="Company name")],
    background: Annotated[str, typer.Option(help="Your background summary")] = "",
    model: Annotated[str, typer.Option(help="OpenAI model")] = "gpt-4o",
    copy: Annotated[bool, typer.Option("--copy", help="Copy output to clipboard")] = False,
):
    """Generate a 'Why this company?' answer for interviews."""
    user = _USER_TEMPLATES["why_company"].format(company=company, background=background)
    result = _call_openai(_SYSTEM_PROMPTS["why_company"], user, model)
    _render(f"Why {company}?", result, copy)


@jobgpt_app.command("behavioral")
def behavioral(
    question: Annotated[str, typer.Argument(help="Behavioral interview question")],
    resume: Annotated[
        Optional[str], typer.Option(help=f"Send the first {_RESUME_LIMIT:,} characters of a UTF-8 resume file to OpenAI.")
    ] = None,
    model: Annotated[str, typer.Option(help="OpenAI model")] = "gpt-4o",
    copy: Annotated[bool, typer.Option("--copy", help="Copy output to clipboard")] = False,
):
    """Generate a STAR-format answer to a behavioral interview question."""
    resume_section = ""
    if resume:
        try:
            with open(resume, encoding="utf-8") as f:
                resume_section = f"Resume context:\n{f.read(_RESUME_LIMIT)}\n\n"
        except (OSError, UnicodeError):
            typer.echo("Could not read resume file. Check the path and UTF-8 encoding.", err=True)
            raise typer.Exit(1) from None

    user = _USER_TEMPLATES["behavioral"].format(question=question, resume_section=resume_section)
    result = _call_openai(_SYSTEM_PROMPTS["behavioral"], user, model)
    _render("Behavioral Answer (STAR)", result, copy)


@jobgpt_app.command("ask")
def ask(
    question: Annotated[str, typer.Argument(help="Any job-search or career question")],
    model: Annotated[str, typer.Option(help="OpenAI model")] = "gpt-4o",
    copy: Annotated[bool, typer.Option("--copy", help="Copy output to clipboard")] = False,
):
    """Ask any career or job-search question."""
    user = _USER_TEMPLATES["general"].format(prompt=question)
    result = _call_openai(_SYSTEM_PROMPTS["general"], user, model)
    _render("Career Advice", result, copy)

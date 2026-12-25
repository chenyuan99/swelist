from swelist.profile import build_profile_report, render_html


def test_profile_report_from_markdown(tmp_path):
    source = tmp_path / "profile.md"
    source.write_text(
        "## Personal Info\n- **Name:** Ada\n---\n"
        "## Career Profile\n- **Goal:** Engineering\n---\n"
        "## Resume\n```\nWorked on tools\n```\n---\n"
        "## Integrations\n- **Tracker:** SQLite\n## Skill Config\n- **Private:** extra\n",
        encoding="utf-8",
    )
    output = tmp_path / "reports" / "profile.html"
    result = build_profile_report(str(source), str(output))
    assert result["profile"] == {
        "personal": {"Name": "Ada"},
        "career": {"Goal": "Engineering"},
        "resume": "Worked on tools",
        "integrations": {"Tracker": "SQLite"},
    }
    assert output.read_text(encoding="utf-8") == render_html(result["profile"])


def test_profile_tables_preserve_order_and_escape_fields():
    url = "https://example.org/me?a=1&b=2"
    html = render_html(
        {
            "personal": {"Name <full>": "A & B", "LinkedIn URL": url},
            "career": {"Goal": "R&D"},
            "resume": "A < B",
            "integrations": {"LinkedIn URL": url},
        }
    )
    sections = ["Personal Info", "Career Profile", "Resume", "Integrations"]
    assert html.count('<table class="info-table">') == 3
    assert [part.split("</h2>")[0] for part in html.split("<h2>")[1:]] == sections
    assert "Name &lt;full&gt;" in html
    assert "A &amp; B" in html
    assert "R&amp;D" in html
    assert "A &lt; B" in html
    assert html.count('<a href="https://example.org/me?a=1&amp;b=2"') == 1


def test_empty_profile_omits_tables():
    html = render_html({"personal": {"Name": "—"}, "career": {"Goal": ""}})
    assert "No profile data found" in html
    assert "<table" not in html


def test_resume_preview_and_non_web_profile_link():
    html = render_html({"personal": {"LinkedIn URL": "httpx:example"}, "resume": "x" * 500 + "hidden"})
    assert "httpx:example" in html
    assert "<a href" not in html
    assert "x" * 500 + "..." in html
    assert "hidden" not in html

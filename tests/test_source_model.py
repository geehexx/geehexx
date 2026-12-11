from __future__ import annotations

from pathlib import Path

from profile_cv.adapters import render_template, to_rendercv
from profile_cv.source import (
    load_repo_schema,
    load_source,
    serialize_source,
    validate_source,
)

ROOT = Path(__file__).resolve().parents[1]
RESUME = ROOT / "resume.yaml"


def test_canonical_yaml_resume_validates_and_contains_portable_sections() -> None:
    resume = load_source(RESUME)
    validate_source(resume, schema=load_repo_schema(ROOT))
    serialized = serialize_source(resume)

    assert resume["basics"]["name"] == "Andrew Crozier"
    assert resume["basics"]["label"] == "Engineering Manager - Applied AI & Platform Systems"
    assert "phone" not in resume["basics"]
    assert resume["basics"]["profiles"][0]["network"] == "LinkedIn"
    assert resume["basics"]["x_contact"]["workAuthorization"] == "Australian citizen"
    assert resume["meta"]["version"] == "1.0.0"
    assert resume["meta"]["canonical"].endswith("/resume.yaml")
    assert len(resume["work"]) >= 9
    assert len(resume["projects"]) >= 9
    assert any(project["name"] == "geehexx" for project in resume["projects"])
    assert any(project["name"] == "library-ops" for project in resume["projects"])
    assert any(project["name"] == "mcp-web" for project in resume["projects"])
    assert any(skill["name"] == "Applied AI & Retrieval" for skill in resume["skills"])
    assert "KrisFlyer" in serialized
    assert "millions of properties" in serialized
    assert all(item["x_profile"]["section"] for item in resume["work"])
    assert all(
        item["x_profile"]["section"] == "omit" or item["x_profile"].get("signal")
        for item in resume["work"]
    )


def test_generated_readme_is_public_safe_and_source_aligned() -> None:
    resume = load_source(RESUME)
    generated = render_template(resume, ROOT / "templates", "README.md.j2")
    current = (ROOT / "README.md").read_text(encoding="utf-8")

    assert generated == current
    assert "andrewcrozier86@gmail.com" not in current
    assert "+66963780780" not in current
    assert "library-ops" in current
    assert "mcp-web" in current
    assert "Sydney-based Australian citizen" in current
    assert "Thailand-based" not in current
    assert "Remote preferred" not in current
    assert "open to hybrid or on-site roles" not in current
    assert "**T3**" in current
    assert "Stealth Startup" not in current
    assert "Australia relocation" not in current
    assert "open to Australia relocation" not in current
    assert "## Engineering Biases" in current
    assert "{{" not in current


def test_generated_ats_markdown_uses_plain_contact_separators() -> None:
    resume = load_source(RESUME)
    generated = render_template(resume, ROOT / "templates", "resume.md.j2")

    first_lines = "\n".join(generated.splitlines()[:5])
    assert " | " not in first_lines
    assert " - LinkedIn:" in first_lines
    assert "[andrewcrozier86@gmail.com](mailto:andrewcrozier86@gmail.com)" in first_lines
    assert "[https://linkedin.com/in/ancrozier](https://linkedin.com/in/ancrozier)" in first_lines
    assert "[https://github.com/geehexx](https://github.com/geehexx)" in first_lines


def test_rendercv_adapter_preserves_resume_sections_without_becoming_canonical() -> None:
    resume = load_source(RESUME)
    rendercv = to_rendercv(resume)
    sections = rendercv["cv"]["sections"]

    assert rendercv["design"]["theme"] == "engineeringresumes"
    assert rendercv["cv"]["phone"] is None
    assert any(
        connection["placeholder"] == "Australian citizen"
        for connection in rendercv["cv"]["custom_connections"]
    )
    assert sections["Experience"][0]["company"] == "T3"
    assert sections["Selected Projects"][0]["name"].startswith("[hitl-mcp-cli](")
    assert "data/resume.rendercv.yaml" not in serialize_source(rendercv)
    for item in sections["Experience"]:
        for highlight in item["highlights"]:
            assert not highlight.lstrip().startswith("-")


def test_canonical_source_controls_project_inclusion_across_outputs() -> None:
    resume = load_source(RESUME)
    readme_projects = [p["name"] for p in resume["projects"] if p["x_profile"]["featured"]]
    resume_projects = [p["name"] for p in resume["projects"] if p["x_resume"]["featured"]]
    profile_sections = {item["name"]: item["x_profile"]["section"] for item in resume["work"]}

    assert set(resume_projects).issubset(set(readme_projects))
    assert "geehexx" not in resume_projects
    assert resume_projects == ["hitl-mcp-cli", "llm-bedrock-converse", "library-ops"]
    assert "msteams-mcp" in readme_projects
    assert "msteams-mcp" not in resume_projects
    assert "PragmaLens" in readme_projects
    assert "PragmaLens" not in resume_projects
    assert profile_sections["Toptal"] in {"career_snapshot", "omit"}
    assert profile_sections["Agoda"] == "omit"
    assert profile_sections["Independent Freelance / Contract Engagements"] == "earlier_work"


def test_t3_engagement_has_consistent_completed_dates_across_resume_outputs() -> None:
    resume = load_source(RESUME)
    engagement = resume["work"][0]
    assert engagement["name"] == "T3"
    assert engagement["startDate"] == "2026-02"
    assert engagement["endDate"] == "2026-06"
    assert engagement["x_display"]["dateLabel"] == "Feb 2026 - Jun 2026"
    markdown = render_template(resume, ROOT / "templates", "resume.md.j2")
    assert "T3" in markdown
    assert "Feb 2026 - Jun 2026" in markdown
    assert "Feb 2026 - Present" not in markdown
    rendercv = to_rendercv(resume)
    experience = rendercv["cv"]["sections"]["Experience"][0]
    assert experience["company"] == "T3"
    assert experience["date"] == "Feb 2026 - Jun 2026"


def test_current_location_and_preferences_do_not_imply_regional_remote_limits() -> None:
    resume = load_source(RESUME)
    assert resume["basics"]["location"]["city"] == "Sydney"
    assert resume["basics"]["location"]["region"] == "New South Wales"
    preference = "Remote preferred; open to hybrid or on-site roles"
    assert "remote" not in resume["basics"]["x_contact"]
    for template in ("README.md.j2", "resume.md.j2", "site_index.html.j2"):
        rendered = render_template(resume, ROOT / "templates", template)
        assert "Sydney" in rendered
        assert "APAC" not in rendered
        assert "overlap" not in rendered
    markdown = render_template(resume, ROOT / "templates", "resume.md.j2")
    assert preference not in markdown
    rendercv = to_rendercv(resume)
    assert all(
        connection["placeholder"] != preference
        for connection in rendercv["cv"]["custom_connections"]
    )
    assert resume["work"][0]["location"] == "Remote / UK client"


def test_ats_markdown_preserves_featured_project_links() -> None:
    resume = load_source(RESUME)
    generated = render_template(resume, ROOT / "templates", "resume.md.j2")
    for project in resume["projects"]:
        if project["x_resume"]["featured"] and project.get("url"):
            assert f"[{project['name']}]({project['url']})" in generated


def test_profile_opener_is_wrapping_prose_not_a_code_block() -> None:
    resume = load_source(RESUME)
    generated = render_template(resume, ROOT / "templates", "README.md.j2")
    opener = resume["meta"]["x_profile"]["opener"]
    # A standalone Markdown paragraph wraps in GitHub; fenced code scrolls.
    assert opener in generated.split("\n\n")
    assert "```text\n" + opener not in generated


def test_resume_prioritizes_experience_and_profile_has_no_heading_level_jump() -> None:
    resume = load_source(RESUME)
    markdown = render_template(resume, ROOT / "templates", "resume.md.j2")
    assert markdown.index("## Summary") < markdown.index("## Experience")
    assert markdown.index("## Experience") < markdown.index("## Technologies")
    profile = render_template(resume, ROOT / "templates", "README.md.j2")
    first_section = profile.index("## Now")
    assert "\n### " not in profile[:first_section]
    assert "not trying to be a pure people manager" not in profile

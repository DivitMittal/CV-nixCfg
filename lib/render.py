#!/usr/bin/env python3
"""Render a JSON Resume document into the cv-data layout CV-nixCfg consumes.

    render.py resume.json OUT_DIR

Writes:
    OUT_DIR/resume.json        the input, normalised
    OUT_DIR/tex/*.tex          moderncv section files \\input{}'d by tex/cv.tex
    OUT_DIR/europass/cv.xml    Europass CV v3.4.0 XML (for europass/build.py)
    OUT_DIR/cv.md              Markdown CV (career-ops input)

Inline text in the resume supports light Markdown:
**bold**, *italic*, `code`, [label](url). Keys prefixed with `x-` are
extensions (see data.example/resume.nix).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

# ── Inline text → LaTeX ──────────────────────────────────────────────

_TEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "|": r"\textbar{}",
    "—": "---",
    "–": "--",
    "→": r"\textrightarrow{}",
    "≈": r"~$\approx$",
    '"': "''",
}


def _tex_plain(s: str) -> str:
    out = "".join(_TEX_SPECIAL.get(c, c) for c in s)
    # Opening double quotes: '' at a word start becomes ``
    out = re.sub(r"(^|[\s(\[])''", r"\1``", out)
    # Abbreviation followed by a space: avoid sentence spacing ("Dept. of")
    out = re.sub(r"\b(Dept|Inc|Ltd|vs|etc|e\.g|i\.e)\. ", r"\1.\\ ", out)
    return out


_INLINE = re.compile(
    r"\[(?P<ltext>[^\]]+)\]\((?P<url>[^)]+)\)"
    r"|\*\*(?P<bold>.+?)\*\*"
    r"|\*(?P<ital>.+?)\*"
    r"|`(?P<code>[^`]+)`"
)


def tex(s: str | None) -> str:
    """Convert inline Markdown to LaTeX, escaping everything else."""
    if not s:
        return ""
    s = " ".join(s.split())
    out, pos = [], 0
    for m in _INLINE.finditer(s):
        out.append(_tex_plain(s[pos : m.start()]))
        if m["url"]:
            out.append(rf"\href{{{m['url']}}}{{{tex(m['ltext'])}}}")
        elif m["bold"]:
            out.append(rf"\textbf{{{tex(m['bold'])}}}")
        elif m["ital"]:
            out.append(rf"\textit{{{tex(m['ital'])}}}")
        else:
            out.append(rf"\texttt{{{_tex_plain(m['code'])}}}")
        pos = m.end()
    out.append(_tex_plain(s[pos:]))
    return "".join(out)


def plain(s: str | None) -> str:
    """Strip inline Markdown to plain text (for Europass)."""
    if not s:
        return ""
    s = " ".join(s.split())
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    return re.sub(r"`([^`]+)`", r"\1", s)


# ── Dates ────────────────────────────────────────────────────────────


def _ym(d: str) -> tuple[str, str | None]:
    parts = d.split("-")
    return parts[0], parts[1] if len(parts) > 1 else None


def _mmyyyy(d: str) -> str:
    y, m = _ym(d)
    return f"{m}/{y}" if m else y


def period(e: dict) -> str:
    start, end = e.get("startDate"), e.get("endDate")
    if not start:
        return _mmyyyy(end) if end else ""
    if not end:
        return f"{_mmyyyy(start)}--Present"
    if start == end:
        return _mmyyyy(start)
    return f"{_mmyyyy(start)}--{_mmyyyy(end)}"


# ── LaTeX sections ───────────────────────────────────────────────────


def _url_label(url: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def _links(links: list[dict]) -> str:
    return r" \textbar{} ".join(
        rf"\href{{{lk['url']}}}{{{tex(lk['label'])}}}" for lk in links
    )


def _stack(keywords: list[str]) -> str:
    return rf"\textit{{Stack: {tex(', '.join(keywords))}}}"


def _body(intro: str | None, items: list[str]) -> str:
    """moderncv \\cventry description: optional intro + optional itemize."""
    parts = []
    if intro:
        parts.append("  " + intro)
    if items:
        parts.append("  \\begin{itemize}")
        parts += [f"    \\item {it}" for it in items]
        parts.append("  \\end{itemize}%")
    elif parts:
        parts[-1] += "%"
    return "{%\n" + "\n".join(parts) + "\n}" if parts else "{}"


def _section(title: str, entries: list[str]) -> str:
    return f"\\section{{{title}}}\n\n" + "\n\n".join(entries) + "\n"


def tex_header(b: dict) -> str:
    first = b.get("x-firstName") or b["name"].split()[0]
    last = b.get("x-lastName") or " ".join(b["name"].split()[1:])
    lines = [rf"\name{{{tex(first)}}}{{{tex(last)}}}"]
    if b.get("phone"):
        lines.append(rf"\phone[mobile]{{{b['phone'].replace(' ', '~')}}}")
    if b.get("email"):
        lines.append(rf"\email{{{b['email']}}}")
    if b.get("url"):
        lines.append(rf"\homepage{{{_url_label(b['url'])}}}")
    extra = []
    for p in b.get("profiles", []):
        net = p["network"].lower()
        if net in ("github", "linkedin", "gitlab", "twitter", "x", "orcid"):
            lines.append(rf"\social[{net}]{{{p['username']}}}")
        elif p.get("url"):
            icon = p.get("x-icon", "faLink")
            extra.append(rf"\{icon}~\href{{{p['url']}}}{{{_url_label(p['url'])}}}")
    if extra:
        lines.append("\\extrainfo{%\n  " + "\n  \\quad\n  ".join(extra) + "%\n}")
    return "\n".join(lines) + "\n"


def tex_summary(b: dict) -> str:
    if not b.get("summary"):
        return ""
    return (
        "\\section{Professional Summary}\n\\cvitem{}{%\n  "
        + tex(b["summary"])
        + "%\n}\n"
    )


def tex_work(work: list[dict], kind: str) -> str:
    entries = []
    for w in work:
        if w.get("x-kind", "work") != kind:
            continue
        items = [tex(h) for h in w.get("highlights", [])]
        if w.get("keywords"):
            items.append(_stack(w["keywords"]))
        if w.get("x-links"):
            items.append(_links(w["x-links"]))
        extra = w.get("x-department") or w.get("x-note") or ""
        entries.append(
            rf"\cventry{{{period(w)}}}{{{tex(w['position'])}}}{{{tex(w['name'])}}}"
            rf"{{{tex(w.get('location'))}}}{{{tex(extra)}}}"
            + _body(tex(w.get("summary")), items)
        )
    if not entries:
        return ""
    title = "Research Experience" if kind == "research" else "Work Experience"
    return _section(title, entries)


def tex_projects(projects: list[dict]) -> str:
    entries = []
    for p in projects:
        title = tex(p["name"])
        if p.get("x-stars"):
            title += rf" \normalfont{{({p['x-stars']}~\faStar)}}"
        url = p.get("url")
        where = rf"\href{{{url}}}{{{_url_label(url)}}}" if url else ""
        items = [tex(h) for h in p.get("highlights", [])]
        if p.get("keywords"):
            items.append(_stack(p["keywords"]))
        entries.append(
            f"\\cventry{{{period(p)}}}%\n  {{{title}}}%\n  {{{where}}}{{}}{{}}%\n"
            + _body(tex(p.get("description")), items)
        )
    return _section("Projects", entries) if entries else ""


def tex_hackathons(awards: list[dict]) -> str:
    entries = []
    for a in awards:
        if a.get("x-kind") != "hackathon":
            continue
        intro = tex(a.get("summary"))
        if a.get("keywords"):
            intro = (intro + "\n  " if intro else "") + _stack(a["keywords"])
        if a.get("x-links"):
            intro += "\n  \\quad " + _links(a["x-links"])
        items = [tex(h) for h in a.get("highlights", [])]
        entries.append(
            rf"\cventry{{{_mmyyyy(a['date'])}}}{{{tex(a['title'])}}}"
            rf"{{{tex(a.get('awarder'))}}}{{{tex(a.get('x-location'))}}}{{}}"
            + _body(intro, items)
        )
    return _section("Hackathons \\& Competitions", entries) if entries else ""


def tex_honours(awards: list[dict]) -> str:
    entries = []
    for a in awards:
        if a.get("x-kind") == "hackathon":
            continue
        rest = ", ".join(x for x in (a.get("x-event"), a.get("awarder")) if x)
        text = rf"\textbf{{{tex(a['title'])}}}" + (f" --- {tex(rest)}" if rest else "")
        entries.append(rf"\cvitem{{{_mmyyyy(a['date'])}}}{{{text}}}")
    return _section("Honours \\& Awards", entries) if entries else ""


def tex_education(education: list[dict]) -> str:
    entries = []
    for e in education:
        title = e.get("studyType", "")
        if e.get("area"):
            title = f"{title} in {e['area']}" if title else e["area"]
        links = _links(e["x-links"]) if e.get("x-links") else ""
        entries.append(
            f"\\cventry{{{period(e)}}}%\n  {{{tex(title)}}}%\n"
            f"  {{{tex(e['institution'])}}}{{{tex(e.get('x-location'))}}}%\n"
            f"  {{{tex(e.get('score'))}}}{{{links}}}"
        )
    return _section("Education \\& Training", entries) if entries else ""


def tex_skills(skills: list[dict]) -> str:
    entries = [
        rf"\cvitem{{\textbf{{{tex(s['name'])}}}}}{{%"
        + "\n  "
        + " /\n  ".join(tex(k) for k in s.get("keywords", []))
        + "%\n}"
        for s in skills
    ]
    return _section("Skills", entries) if entries else ""


_CEFR_ORDER = [
    ("listening", "Listening"),
    ("reading", "Reading"),
    ("writing", "Writing"),
    ("spokenProduction", "Spoken Production"),
    ("spokenInteraction", "Spoken Interaction"),
]


def tex_languages(languages: list[dict]) -> str:
    entries = []
    for lang in languages:
        if lang.get("x-native"):
            entries.append(rf"\cvitem{{Mother tongue}}{{{tex(lang['language'])}}}")
            continue
        cefr = lang.get("x-cefr")
        if cefr:
            levels = r" \textbar{} ".join(
                f"{label}: {cefr[k]}" for k, label in _CEFR_ORDER if k in cefr
            )
            cert = lang.get("x-certificate")
            text = (f"{tex(cert)} ---\n  " if cert else "") + levels
            entries.append(rf"\cvitem{{{tex(lang['language'])}}}{{%" + f"\n  {text}%\n}}")
        else:
            entries.append(
                rf"\cvitem{{{tex(lang['language'])}}}{{{tex(lang.get('fluency'))}}}"
            )
    return _section("Language Skills", entries) if entries else ""


def render_tex(r: dict) -> dict[str, str]:
    b = r.get("basics", {})
    work = r.get("work", [])
    awards = r.get("awards", [])
    return {
        "header": tex_header(b),
        "summary": tex_summary(b),
        "skills": tex_skills(r.get("skills", [])),
        "experience": tex_work(work, "work"),
        "research": tex_work(work, "research"),
        "projects": tex_projects(r.get("projects", [])),
        "hackathons": tex_hackathons(awards),
        "honours": tex_honours(awards),
        "education": tex_education(r.get("education", [])),
        "languages": tex_languages(r.get("languages", [])),
    }


# ── Europass XML ─────────────────────────────────────────────────────

_COUNTRIES = {
    "IN": "India",
    "NL": "Netherlands",
    "SG": "Singapore",
    "FR": "France",
    "DE": "Germany",
    "GB": "United Kingdom",
    "US": "United States",
}
_EQF_LABELS = {
    5: "Short-cycle tertiary education",
    6: "Bachelor or equivalent",
    7: "Master or equivalent",
    8: "Doctoral or equivalent",
}
# Europass WebsiteUse codes are limited to personal/business/blog/portfolio;
# profile sites get a free-text Label only.


class X:
    """Tiny indented XML writer."""

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.depth = 0

    def open(self, tag: str, attrs: str = "") -> None:
        self.lines.append("  " * self.depth + f"<{tag}{attrs}>")
        self.depth += 1

    def close(self, tag: str) -> None:
        self.depth -= 1
        self.lines.append("  " * self.depth + f"</{tag}>")

    def leaf(self, tag: str, text: str | None = None) -> None:
        pad = "  " * self.depth
        self.lines.append(
            f"{pad}<{tag}/>" if text is None else f"{pad}<{tag}>{xml_escape(text)}</{tag}>"
        )

    def coded(self, tag: str, code: str, label: str | None = None) -> None:
        self.open(tag)
        self.leaf("Code", code)
        if label:
            self.leaf("Label", label)
        self.close(tag)

    def country(self, code: str | None) -> None:
        if not code:
            return
        self.open("ContactInfo")
        self.open("Address")
        self.open("Contact")
        self.coded("Country", code, _COUNTRIES.get(code))
        self.close("Contact")
        self.close("Address")
        self.close("ContactInfo")

    def date(self, tag: str, d: str) -> None:
        # Europass DateType: attributes only, e.g. <From year="2024" month="--07"/>
        y, m = _ym(d)
        month = f' month="--{m}"' if m else ""
        self.lines.append("  " * self.depth + f'<{tag} year="{y}"{month}/>')

    def period(self, e: dict) -> None:
        self.open("Period")
        self.date("From", e["startDate"])
        if e.get("endDate"):
            self.date("To", e["endDate"])
        else:
            self.leaf("Current", "true")
        self.close("Period")


def _activities(w: dict) -> str:
    parts = [plain(w.get("summary"))] + [plain(h) for h in w.get("highlights", [])]
    return " ".join(p if p.endswith(".") else p + "." for p in parts if p)


def render_europass(r: dict) -> str:
    b = r.get("basics", {})
    meta = r.get("meta", {}).get("x-europass", {})
    created = meta.get("creationDate", "1970-01-01")
    updated = meta.get("lastUpdateDate", created)
    x = X()
    x.open(
        "SkillsPassport",
        ' xmlns="http://europass.cedefop.europa.eu/Europass"'
        ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
        ' xsi:schemaLocation="http://europass.cedefop.europa.eu/Europass'
        ' http://europass.cedefop.europa.eu/xml/v3.4.0/EuropassSchema.xsd"'
        ' locale="en"',
    )
    x.open("DocumentInfo")
    x.leaf("DocumentType", "ECV")
    x.leaf("CreationDate", f"{created}T00:00:00.000Z")
    x.leaf("LastUpdateDate", f"{updated}T00:00:00.000Z")
    x.leaf("XSDVersion", "V3.4")
    x.leaf("Generator", "CV-nixCfg (generated from JSON Resume)")
    x.leaf("Comment", "Generated from resume.nix by CV-nixCfg lib/render.py.")
    x.leaf("EuropassLogo", "true")
    x.close("DocumentInfo")

    x.open("LearnerInfo")
    # Identification
    x.open("Identification")
    x.open("PersonName")
    x.leaf("FirstName", b.get("x-firstName") or b["name"].split()[0])
    x.leaf("Surname", b.get("x-lastName") or " ".join(b["name"].split()[1:]))
    x.close("PersonName")
    x.open("ContactInfo")
    cc = b.get("location", {}).get("countryCode")
    if cc:
        x.open("Address")
        x.open("Contact")
        x.coded("Country", cc, _COUNTRIES.get(cc))
        x.close("Contact")
        x.close("Address")
    if b.get("email"):
        x.open("Email")
        x.leaf("Contact", b["email"])
        x.close("Email")
    if b.get("phone"):
        x.open("TelephoneList")
        x.open("Telephone")
        x.leaf("Contact", b["phone"])
        x.coded("Use", "mobile", "Mobile")
        x.close("Telephone")
        x.close("TelephoneList")
    sites = []
    if b.get("url"):
        sites.append((b["url"], "personal", None))
    for p in b.get("profiles", []):
        if p.get("url"):
            sites.append((p["url"], None, p["network"]))
    if sites:
        x.open("WebsiteList")
        for url, code, label in sites:
            x.open("Website")
            x.leaf("Contact", url)
            x.open("Use")
            if code:
                x.leaf("Code", code)
            if label:
                x.leaf("Label", label)
            x.close("Use")
            x.close("Website")
        x.close("WebsiteList")
    x.close("ContactInfo")
    nat = b.get("x-nationality")
    if nat:
        x.open("Demographics")
        x.open("NationalityList")
        x.coded("Nationality", nat["code"], nat.get("label"))
        x.close("NationalityList")
        x.close("Demographics")
    x.close("Identification")

    if b.get("label"):
        x.open("Headline")
        x.open("Description")
        x.leaf("Label", b["label"])
        x.close("Description")
        x.close("Headline")

    # Work (work + research), most recent first
    work = sorted(r.get("work", []), key=lambda w: w["startDate"], reverse=True)
    if work:
        x.open("WorkExperienceList")
        for w in work:
            x.open("WorkExperience")
            x.period(w)
            x.open("Position")
            x.leaf("Label", w["position"])
            x.close("Position")
            x.leaf("Activities", _activities(w))
            x.open("Employer")
            name = w["name"]
            if w.get("x-department"):
                name += f" — {w['x-department']}"
            x.leaf("Name", name)
            x.country(w.get("x-countryCode"))
            x.close("Employer")
            x.close("WorkExperience")
        x.close("WorkExperienceList")

    edu = r.get("education", [])
    if edu:
        x.open("EducationList")
        for e in edu:
            x.open("Education")
            x.period(e)
            title = e.get("studyType", "")
            if e.get("area"):
                title = f"{title} in {e['area']}" if title else e["area"]
            if e.get("score"):
                title += f" ({e['score'].replace(' | ', ', ')})"
            x.leaf("Title", title)
            x.open("Organisation")
            x.leaf("Name", e["institution"])
            x.country(e.get("x-countryCode"))
            x.close("Organisation")
            lvl = e.get("x-eqfLevel")
            if lvl:
                x.coded("Level", str(lvl), _EQF_LABELS.get(lvl))
            x.close("Education")
        x.close("EducationList")

    # Skills (Europass SkillSetType: Linguistic, then free-text categories)
    langs = r.get("languages", [])
    skills = r.get("skills", [])
    if langs or skills:
        x.open("Skills")
        if langs:
            x.open("Linguistic")
            native = [l for l in langs if l.get("x-native")]
            foreign = [l for l in langs if not l.get("x-native")]
            if native:
                x.open("MotherTongueList")
                for lang in native:
                    x.open("MotherTongue")
                    x.open("Description")
                    x.leaf("Label", lang["language"])
                    x.close("Description")
                    x.close("MotherTongue")
                x.close("MotherTongueList")
            if foreign:
                x.open("ForeignLanguageList")
            for lang in foreign:
                x.open("ForeignLanguage")
                x.open("Description")
                x.leaf("Label", lang["language"])
                x.close("Description")
                cefr = lang.get("x-cefr")
                if cefr:
                    x.open("ProficiencyLevel")
                    for k, tag in (
                        ("listening", "Listening"),
                        ("reading", "Reading"),
                        ("spokenInteraction", "SpokenInteraction"),
                        ("spokenProduction", "SpokenProduction"),
                        ("writing", "Writing"),
                    ):
                        if k in cefr:
                            x.leaf(tag, cefr[k])
                    x.close("ProficiencyLevel")
                if lang.get("x-certificate"):
                    x.open("VerifiedBy")
                    x.open("Certificate")
                    x.leaf("Title", lang["x-certificate"])
                    x.close("Certificate")
                    x.close("VerifiedBy")
                x.close("ForeignLanguage")
            if foreign:
                x.close("ForeignLanguageList")
            x.close("Linguistic")
        if skills:
            x.open("JobRelated")
            x.leaf(
                "Description",
                "\n".join(
                    f"{s['name']}: " + "; ".join(s.get("keywords", [])) for s in skills
                ),
            )
            x.close("JobRelated")
        x.close("Skills")

    awards = r.get("awards", [])
    if awards:
        x.open("AchievementList")
        for a in awards:
            x.open("Achievement")
            title = a["title"]
            if a.get("x-event"):
                title += f" — {a['x-event']}"
            x.coded("Title", "honors_awards", title)
            desc = f"{_mmyyyy(a['date'])}. {a.get('awarder') or ''}".rstrip(". ")
            if a.get("summary"):
                desc += f". {plain(a['summary'])}"
            x.leaf("Description", desc)
            x.close("Achievement")
        x.close("AchievementList")

    x.close("LearnerInfo")
    x.close("SkillsPassport")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + "\n".join(x.lines) + "\n"


def render_markdown(r: dict) -> str:
    """Plain Markdown CV (career-ops reads this as cv.md)."""
    b = r.get("basics", {})
    out = [f"# {b['name']}", ""]
    if b.get("label"):
        out += [f"**{b['label']}**", ""]
    contact = [b.get("email"), b.get("phone"), b.get("url")]
    contact += [p["url"] for p in b.get("profiles", []) if p.get("url")]
    out += [" | ".join(c for c in contact if c), ""]
    if b.get("summary"):
        out += ["## Summary", "", " ".join(b["summary"].split()), ""]

    def bullets(e: dict) -> list[str]:
        lines = [f"- {' '.join(h.split())}" for h in e.get("highlights", [])]
        if e.get("keywords"):
            lines.append(f"- *Stack: {', '.join(e['keywords'])}*")
        for lk in e.get("x-links", []):
            lines.append(f"- [{lk['label']}]({lk['url']})")
        return lines

    def dates(e: dict) -> str:
        return period(e).replace("--", " - ")

    if r.get("skills"):
        out += ["## Skills", ""]
        out += [f"- **{s['name']}:** {'; '.join(s.get('keywords', []))}" for s in r["skills"]]
        out.append("")
    for kind, title in (("work", "Experience"), ("research", "Research")):
        items = [w for w in r.get("work", []) if w.get("x-kind", "work") == kind]
        if not items:
            continue
        out += [f"## {title}", ""]
        for w in items:
            out += [f"### {w['position']}, {w['name']}", f"*{dates(w)}* | {w.get('location', '')}", ""]
            if w.get("summary"):
                out += [" ".join(w["summary"].split()), ""]
            out += bullets(w) + [""]
    if r.get("projects"):
        out += ["## Projects", ""]
        for p in r["projects"]:
            head = f"### [{p['name']}]({p['url']})" if p.get("url") else f"### {p['name']}"
            out += [head, f"*{dates(p)}*", ""]
            if p.get("description"):
                out += [p["description"], ""]
            out += bullets(p) + [""]
    if r.get("awards"):
        out += ["## Awards & Competitions", ""]
        for a in r["awards"]:
            ev = f" ({a['x-event']})" if a.get("x-event") else ""
            out.append(f"### {a['title']}{ev}")
            out += [f"*{_mmyyyy(a['date'])}* | {a.get('awarder', '')}", ""]
            if a.get("summary"):
                out += [" ".join(a["summary"].split()), ""]
            out += bullets(a) + [""]
    if r.get("education"):
        out += ["## Education", ""]
        for e in r["education"]:
            t = " in ".join(x for x in (e.get("studyType"), e.get("area")) if x)
            out += [f"### {t}, {e['institution']}", f"*{dates(e)}*" + (f" | {e['score']}" if e.get("score") else ""), ""]
    if r.get("languages"):
        out += ["## Languages", ""]
        for lang in r["languages"]:
            lvl = "Native" if lang.get("x-native") else lang.get("x-certificate") or lang.get("fluency", "")
            cefr = lang.get("x-cefr")
            if cefr:
                lvl += " (" + ", ".join(f"{lab}: {cefr[k]}" for k, lab in _CEFR_ORDER if k in cefr) + ")"
            out.append(f"- **{lang['language']}:** {lvl}")
        out.append("")
    return "\n".join(out)


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    resume = json.loads(src.read_text())
    (out / "tex").mkdir(parents=True, exist_ok=True)
    (out / "europass").mkdir(parents=True, exist_ok=True)
    (out / "resume.json").write_text(json.dumps(resume, indent=2, ensure_ascii=False) + "\n")
    for name, body in render_tex(resume).items():
        (out / "tex" / f"{name}.tex").write_text(body)
    (out / "europass" / "cv.xml").write_text(render_europass(resume))
    (out / "cv.md").write_text(render_markdown(resume))


if __name__ == "__main__":
    main()

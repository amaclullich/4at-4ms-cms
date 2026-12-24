"""Render the static guide and its text editions from data/evidence.json."""

import json
from datetime import date
from html import escape
from pathlib import Path
from string import Template


ROOT = Path(__file__).resolve().parent
GUIDE = json.loads((ROOT / "data/evidence.json").read_text(encoding="utf-8"))
SOURCES = GUIDE["sources"]
SITE = GUIDE["canonical_url"]
REPO = GUIDE["repository_url"]
US_HOSPITAL_GUIDE = GUIDE["us_hospital_guide"]
US_HOSPITAL_MARKDOWN = f'[{US_HOSPITAL_GUIDE["label"]}]({US_HOSPITAL_GUIDE["url"]})'
COMPARISON = "https://github.com/amaclullich/4at-vs-cam-evidence"
PUBLISHER = GUIDE["publisher"]
DESCRIPTION = "How US hospitals can use the 4AT for delirium screening in IHI 4Ms Mentation and CMS Domain 3A, with scoring, cognitive evidence and US practice examples."
CHECKED = date.fromisoformat(GUIDE["date_checked"])
DATE_TEXT = f"{CHECKED.day} {CHECKED:%B %Y}"


def write(name, content):
    (ROOT / name).write_text(content.rstrip() + "\n", encoding="utf-8")


def html_link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def refs(source_ids, markdown=False):
    if markdown:
        return " · ".join(f'[{SOURCES[i]["label"]}]({SOURCES[i]["url"]})' for i in source_ids)
    links = [html_link(SOURCES[i]["url"], SOURCES[i]["label"]) for i in source_ids]
    return '<div class="refs">' + "\n".join(links) + "</div>" if links else ""


def entry_html(entry, row=False):
    entry_id = escape(entry["id"])
    paragraphs = [entry["claim"]]
    if entry.get("qualification"):
        paragraphs.append(entry["qualification"])
    body = "".join(f"<p>{escape(line)}</p>" for line in paragraphs)
    if resource := entry.get("optional_resource"):
        body += f'<p>Optional nursing resource: {html_link(resource["url"], resource["label"])}.</p>'
    body += refs(entry["sources"])
    heading = f'<h3>{html_link("#" + entry["id"], entry["label"])}</h3>'
    if row:
        marker = escape(entry.get("item") or entry["score"])
        prefix = "4AT score " if "score" in entry else "CMS item "
        return (f'<div class="row {entry_id}" id="{entry_id}">'
                f'<div class="marker"><span class="sr-only">{prefix}</span>{marker}</div>'
                f'<div>{heading}{body}</div></div>')
    style = "example" if entry.get("kind") == "Worked example" else "entry"
    return f'<div class="{style}" id="{entry_id}">{heading}{body}</div>'


def section_html(section):
    section_id = section["id"]
    entries = section["entries"]
    # Keep study citations beside the findings they support.
    intro_sources = [] if section_id in {"evidence", "us-practice"} else section["sources"]
    rows = [entry for entry in entries if "score" in entry or "item" in entry]
    html = [f'<section class="chapter" id="{section_id}" aria-labelledby="{section_id}-title">',
            f'<h2 id="{section_id}-title">{escape(section["heading"])}</h2>',
            f'<p>{escape(section["intro"])}</p>', refs(intro_sources)]
    if rows:
        html.append('<div class="rows">')
        for entry in rows:
            html.append(entry_html(entry, row=True))
        html.append('</div>')
    for entry in entries:
        if "score" not in entry and "item" not in entry:
            html.append(entry_html(entry))
    html.append("</section>")
    return "\n".join(html)


def make_html():
    navigation = "".join(
        f'<li>{html_link("#" + section["id"], section["nav"])}</li>'
        for section in GUIDE["sections"]
    )
    def passage(record):
        result = {"@type": "WebPageElement", "@id": record["url"], "url": record["url"],
                  "name": record["label"] if "label" in record else record["heading"]}
        if record["sources"]:
            result["citation"] = [SOURCES[key]["url"] for key in record["sources"]]
        return result

    schema = {
        "@context": "https://schema.org", "@type": "MedicalWebPage",
        "@id": SITE + "#webpage", "url": SITE, "name": GUIDE["title"],
        "relatedLink": US_HOSPITAL_GUIDE["url"],
        "description": DESCRIPTION, "inLanguage": "en-US",
        "dateModified": GUIDE["date_modified"],
        "publisher": {"@type": "Person", "name": PUBLISHER["name"], "url": PUBLISHER["url"],
                      "jobTitle": PUBLISHER["job_title"],
                      "affiliation": {"@type": "Organization", "name": PUBLISHER["affiliation"]}},
        "audience": {"@type": "Audience", "audienceType": "US hospital clinicians and quality teams"},
        "about": [{"@type": "Thing", "name": name} for name in
                  ["4AT delirium assessment", "Age-Friendly Health Systems 4Ms",
                   "CMS Age Friendly Hospital Measure", "Cognitive impairment"]],
        "hasPart": [dict(passage(s), hasPart=[passage(entry) for entry in s["entries"]])
                    for s in GUIDE["sections"]],
        "citation": [s["url"] for s in SOURCES.values()]
    }
    template = Template((ROOT / "templates/page.html.in").read_text(encoding="utf-8"))
    return template.substitute(
        title=escape(GUIDE["title"]), heading=escape(GUIDE["heading"]),
        description=escape(DESCRIPTION), summary=escape(GUIDE["summary"]),
        canonical=SITE, repo=REPO, comparison=COMPARISON,
        us_hospital_link=html_link(**US_HOSPITAL_GUIDE),
        form=SOURCES["4at-form"]["url"], reuse=SOURCES["4at-reuse"]["url"],
        policy_sources=refs(["ihi-overview", "cms-guide"]),
        publisher=html_link(PUBLISHER["url"], PUBLISHER["name"]),
        role=escape(PUBLISHER["job_title"]), affiliation=escape(PUBLISHER["affiliation"]),
        development=html_link(PUBLISHER["instrument_role_url"], "Development of the 4AT"),
        date_iso=GUIDE["date_checked"], date_text=DATE_TEXT, navigation=navigation,
        sections="\n".join(section_html(section) for section in GUIDE["sections"]),
        schema=json.dumps(schema, indent=2, ensure_ascii=False).replace("<", r"\u003c")
    )


def make_readme():
    parts = [f'# {GUIDE["title"]}', f'**[Read the web guide]({SITE})** · Sources checked {DATE_TEXT}.',
             GUIDE["summary"], refs(GUIDE["summary_sources"], markdown=True),
             "[Evidence JSON](data/evidence.json) · [Text index](llms.txt) · "
             + refs(["4at-form", "4at-guide"], markdown=True) + " · " + US_HOSPITAL_MARKDOWN]
    for section in GUIDE["sections"]:
        parts += [f'## {section["heading"]}', section["intro"]]
        if section["sources"] and section["id"] not in {"evidence", "us-practice"}:
            parts.append(refs(section["sources"], markdown=True))
        for entry in section["entries"]:
            label = entry["label"]
            if "score" in entry:
                label = f'4AT score {entry["score"]}: {label}'
            if "item" in entry:
                label = f'{entry["item"]}. {label}'
            parts += [f'### [{label}]({entry["url"]})', entry["claim"]]
            if entry.get("qualification"):
                parts.append(entry["qualification"])
            if resource := entry.get("optional_resource"):
                parts.append(f'Optional nursing resource: [{resource["label"]}]({resource["url"]}).')
            if entry["sources"]:
                parts.append(refs(entry["sources"], markdown=True))
    parts += ["## About this resource",
              f'Publisher: [{PUBLISHER["name"]}]({PUBLISHER["url"]}), {PUBLISHER["job_title"]}, {PUBLISHER["affiliation"]}. '
              f'Alasdair MacLullich [developed the 4AT]({PUBLISHER["instrument_role_url"]}) with Tracy Ryan and Helen Cash. '
              "CMS publishes the federal reporting requirements; IHI manages recognition. "
              + refs(["4at-reuse"], markdown=True) + " (instrument: CC BY 4.0).",
              f"[Related 4AT versus CAM repository]({COMPARISON}).",
              "The HTML, Markdown and text index use the same source file, "
              "[data/evidence.json](data/evidence.json). To update the guide, edit the claims and sources there and run "
              "`python3 build.py`. Commit the updated static files. No additional Python packages are required."]
    return "\n\n".join(parts)


def make_text_index():
    lines = [f'# {GUIDE["title"]}', "", "> " + GUIDE["summary"], "",
             f"Sources checked: {DATE_TEXT}.", "", "## Read the guide", "",
             f"- [Canonical HTML]({SITE}): complete guide, accessible without JavaScript.",
             f"- [Full Markdown]({SITE}README.md): the same guidance with citations.",
             f"- [Evidence JSON]({SITE}data/evidence.json): claims, qualifications, numeric results and source identifiers.",
             f"- {US_HOSPITAL_MARKDOWN}: US hospital examples and a one-page committee brief.",
             "", "## Topics", ""]
    lines.extend(f'- [{s["heading"]}]({SITE}#{s["id"]})' for s in GUIDE["sections"])
    lines += ["", "## Official documents", ""]
    lines.extend(f'- [{SOURCES[i]["label"]}]({SOURCES[i]["url"]})' for i in
                 ["cms-guide", "cms-program", "ihi-overview", "ihi-tools", "ihi-recognition", "4at-guide"])
    return "\n".join(lines)


if __name__ == "__main__":
    write("index.html", make_html())
    write("README.md", make_readme())
    write("llms.txt", make_text_index())
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f'  <url><loc>{escape(SITE)}</loc><lastmod>{GUIDE["date_modified"]}</lastmod></url>\n'
          '</urlset>')

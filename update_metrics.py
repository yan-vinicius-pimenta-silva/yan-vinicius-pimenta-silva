"""Generate the README dashboard from public GitHub data."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

LOGIN = "yan-vinicius-pimenta-silva"
TIME_ZONE = ZoneInfo("America/Sao_Paulo")
API = "https://api.github.com"
PROFILE_PATH = Path(__file__).resolve().parents[1]
MUTED = "#a2adb8"
TEXT = "#e6edf3"
BLUE = "#79b8ff"
GREEN = "#3fb950"
LEVELS = ("#1d2731", "#124d31", "#197143", "#279b54", "#4cc36b")
LANGUAGE_COLORS = {
    "C#": "#178600", "C++": "#f34b7d", "C": "#aeb4bb", "CSS": "#a98cdd", "Hack": "#a3c9d3",
    "HTML": "#e96942", "JavaScript": "#f1e05a", "Lua": "#7d86e2", "PHP": "#8294ca",
    "Python": "#6cadd9", "TypeScript": "#4187cf", "Shell": "#89e051", "Outras": "#8b949e",
}


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.labels = {}
        self.tooltip = None

    def handle_starttag(self, tag, pairs):
        values = dict(pairs)
        key = values.get("id", "")
        if tag == "td" and key.startswith("contribution-day-component-") and "data-date" in values:
            self.days[key] = values["data-date"], int(values["data-level"])
        if tag == "tool-tip":
            target = values.get("for", "")
            if target.startswith("contribution-day-component-"):
                self.tooltip = target
                self.labels[target] = ""

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tooltip = None

    def handle_data(self, text):
        if self.tooltip is not None:
            self.labels[self.tooltip] += text

    def entries(self):
        items = {}
        for key, (day, level) in self.days.items():
            label = self.labels.get(key, "").strip()
            count = re.match(r"([0-9,]+) contributions?\b", label)
            if count:
                items[day] = [int(count[1].replace(",", "")), level]
            elif label.startswith("No contributions"):
                items[day] = [0, level]
            else:
                raise ValueError(f"Rótulo de contribuição ausente para {day}")
        if len(items) < 350:
            raise ValueError("Calendário anual incompleto")
        return dict(sorted(items.items()))


def read_url(url, github_api=False):
    headers = {"User-Agent": f"{LOGIN}-profile-dashboard", "Accept-Language": "en-US"}
    if github_api:
        headers["Accept"] = "application/vnd.github+json"
        headers["X-GitHub-Api-Version"] = "2022-11-28"
        token = os.environ.get("GH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=25) as response:
        return response.read().decode("utf-8")


def api(path):
    return json.loads(read_url(API + path, github_api=True))


def pages(path, **params):
    page = 1
    while True:
        query = urlencode(dict(params, page=page, per_page=100))
        values = api(f"{path}?{query}")
        yield from values
        if len(values) < 100:
            break
        page += 1


def collect_repo(repo, start):
    path = f"/repos/{LOGIN}/{quote(repo['name'], safe='')}"
    try:
        languages = api(f"{path}/languages")
        commits = [
            (commit["sha"], commit["commit"]["author"]["date"])
            for commit in pages(f"{path}/commits", author=LOGIN, since=start, sha=repo["default_branch"])
        ]
    except HTTPError as error:
        if error.code != 409:  # GitHub reports a conflict for a repository with no commits.
            raise
        return {}, []
    return languages, commits


def fetch():
    profile = api(f"/users/{LOGIN}")
    repos = list(pages(f"/users/{LOGIN}/repos", type="owner"))
    calendar_parser = CalendarParser()
    calendar_parser.feed(read_url(f"https://github.com/users/{LOGIN}/contributions"))
    calendar = calendar_parser.entries()
    latest = datetime.now(TIME_ZONE).date()
    start = (latest - timedelta(days=365)).isoformat() + "T00:00:00Z"
    owned = [repo for repo in repos if not repo["fork"] and not repo["private"]]
    languages = Counter()
    commits = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for repo_languages, repo_commits in pool.map(lambda repo: collect_repo(repo, start), owned):
            languages.update(repo_languages)
            commits.update(repo_commits)
    return {
        "date": latest.isoformat(), "calendar": calendar, "languages": languages,
        "repo_languages": Counter(repo["language"] for repo in owned if repo["language"]),
        "commits": list(commits.values()), "repos": len(repos), "owned": len(owned),
        "stars": sum(repo["stargazers_count"] for repo in owned),
        "forks": sum(repo["forks_count"] for repo in owned), "followers": profile["followers"],
        "following": profile["following"], "since": profile["created_at"][:4],
    }


def text(x, y, value, size=12, color=TEXT, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'


def rect(x, y, w, h, color, radius=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def polygon(points, color):
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polygon points="{points}" fill="{color}"/>'


GLYPHS = {
    "person": "M5 11c0-3 6-3 6 0m-4-6a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
    "clock": "M14 8a6 6 0 1 1-12 0a6 6 0 1 1 12 0M8 4.6V8l2.7 1.5",
    "repos": "M4 2h8v12H4zM6 2v12m2-9h2m-2 3h2",
    "star": "M8 2l1.7 3.7 4 .5-3 2.7.8 4.2L8 11l-3.5 2.1.8-4.2-3-2.7 4-.5z",
    "fork": "M4.5 3v3.5A2.5 2.5 0 0 0 7 9h1m3-6v3.5A2.5 2.5 0 0 1 8.5 9H8v4",
    "chart": "M2 13h12M4 10v-3m4 3V3m4 7V5",
    "code": "M5 4L2 8l3 4m6-8 3 4-3 4m-2-9-2 10",
    "link": "M6.5 6.5l3-3a2.3 2.3 0 0 1 3.3 3.3l-2 2m-1.3.7-3 3a2.3 2.3 0 0 1-3.3-3.3l2-2M6 10l4-4",
    "calendar": "M3 4h10v10H3zM3 7h10M6 2v4m4-4v4",
    "rocket": "M5 10c1-5 3-7 8-8 0 4-2 7-7 9m-2-1-2 2 3 1m4-3-1 4m3-9h.1M3 13l-1 2",
    "folder": "M2 4h5l1.5 2H14v7H2z",
}


def glyph(name, x, y):
    return f'<path d="{GLYPHS[name]}" transform="translate({x} {y})" fill="none" stroke="{MUTED}" stroke-width="1.15" stroke-linecap="round" stroke-linejoin="round"/>'


def label(x, y, icon, title, color=BLUE, size=14):
    return glyph(icon, x, y - 12) + text(x + 20, y, title, size, color, 550)


def bars(values, labels, x, baseline, width, height):
    peak = max(max(values), 1)
    stride = width / len(values)
    bar_width = min(9, stride * .6)
    items = []
    for index, (value, caption) in enumerate(zip(values, labels)):
        center = round(x + stride * (index + .5), 2)
        bar_height = round(max(2, value / peak * height), 2)
        items.append(rect(round(center - bar_width / 2, 2), round(baseline - bar_height, 2),
                          round(bar_width, 2), bar_height, GREEN if value else "#283440", 2))
        if value:
            items.append(text(center, round(baseline - bar_height - 4, 2), value, 9, MUTED, 500, "middle"))
        items.append(text(center, baseline + 12, caption, 8, MUTED, anchor="middle"))
    return "".join(items)


def logo_tiles(icons):
    shapes = []
    for index, item in enumerate(icons):
        x = 10 + 31 * (index % 12)
        y = 438 + 30 * (index // 12)
        fill = item["color"]
        red, green, blue = (int(fill[i:i+2], 16) for i in (1, 3, 5))
        dark_ink = .213 * red + .715 * green + .072 * blue < 100
        base = "#dce4ea" if dark_ink else "#18202a"
        shapes.extend([
            f'<g><title>{escape(item["name"])}</title>',
            rect(x, y, 23, 23, base, 4),
            f'<path d="{item["path"]}" fill="{fill}" transform="translate({x + 3} {y + 3}) scale(.70833)"/></g>',
        ])
    return "".join(shapes)


def summary_panel(data, extras):
    recent = list(data["calendar"].values())[-112:]
    weeks = [sum(count for count, _ in recent[i:i + 7]) for i in range(0, len(recent), 7)]
    peak = max(max(weeks), 1)
    local_commits = [datetime.fromisoformat(value).astimezone(TIME_ZONE) for value in data["commits"]]
    hours = Counter(item.hour for item in local_commits)
    weekdays = Counter(item.weekday() for item in local_commits)
    parts = [
        label(9, 19, "person", "Yan Vinícius Pimenta Silva", size=16),
        label(9, 42, "clock", f"No GitHub desde {data['since']}", MUTED, 12),
        label(9, 63, "person", f"{data['followers']} seguidores", MUTED, 12),
        label(9, 85, "repos", f"{data['repos']} repositórios públicos", BLUE, 13),
        label(9, 107, "folder", f"{data['owned']} projetos próprios", MUTED, 12),
        label(9, 128, "person", f"Segue {data['following']} perfis", MUTED, 12),
        label(219, 70, "star", f"{data['stars']} estrelas recebidas", MUTED, 12),
        label(219, 92, "fork", f"{data['forks']} forks recebidos", MUTED, 12),
        label(219, 114, "chart", f"{len(local_commits)} commits nas branches padrão", MUTED, 11),
        label(9, 165, "chart", "Hábitos de código e atividade"),
        text(210, 193, "Commits por hora · horário de Brasília", 12, BLUE, 500, "middle"),
        bars([hours[i] for i in range(24)], [f"{i:02}" for i in range(24)], 9, 261, 400, 50),
        text(99, 302, "Commits por dia da semana", 12, BLUE, 500, "middle"),
        bars([weekdays[i] for i in range(7)], ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"],
             9, 373, 185, 50),
        text(312, 302, "Linguagem principal dos projetos", 12, BLUE, 500, "middle"),
        label(9, 423, "code", "Tecnologias e ferramentas"),
        logo_tiles(extras["icons"]),
    ]
    parts.extend(rect(220 + i * 11, 29, 8, 8, LEVELS[min(4, round(4 * value / peak))], 1.5)
                 for i, value in enumerate(weeks))
    parts.append(text(219, 52, "Atividade nas últimas 16 semanas", 11, MUTED))
    project_counts = Counter(data["repo_languages"])
    for index, (language, count) in enumerate(project_counts.most_common(3)):
        y = 320 + index * 20
        share = count / project_counts.total()
        parts.extend([
            text(272, y + 8, language, 10, MUTED, anchor="end"),
            rect(279, y, 95, 7, "#273443", 2),
            rect(279, y, round(95 * share, 2), 7, GREEN, 2),
            text(406, y + 8, f"{share:.0%}", 10, MUTED, anchor="end"),
        ])
    return "".join(parts)


def isometric(calendar):
    end = date.fromisoformat(next(reversed(calendar)))
    first = end - timedelta(weeks=51, days=(end.weekday() + 1) % 7)
    items = []
    for day_offset in range((end - first).days + 1):
        day = first + timedelta(days=day_offset)
        if day.isoformat() not in calendar:
            continue
        count, level = calendar[day.isoformat()]
        week, weekday = divmod(day_offset, 7)
        x = 50 + 3.95 * week - 4.15 * weekday
        y = 161 + 1.46 * week + 4.23 * weekday
        lift = (0, 5, 11, 19, 28)[level]
        top = [(x, y - lift), (x + 3.75, y + 1.35 - lift),
               (x - .2, y + 5.39 - lift), (x - 3.95, y + 4.04 - lift)]
        colors_front = ("#1d2731", "#0e3b24", "#145333", "#177342", "#26804b")
        colors_side = ("#1d2731", "#103925", "#105231", "#13673b", "#1e824a")
        shapes = []
        if lift:
            for first_corner, last_corner, color in ((2, 3, colors_front[level]), (1, 2, colors_side[level])):
                xa, ya = top[first_corner]
                xb, yb = top[last_corner]
                shapes.append(polygon([(xa, ya), (xb, yb), (xb, yb + lift), (xa, ya + lift)], color))
        shapes.append(polygon(top, LEVELS[level]))
        caption = f"{day.strftime('%d/%m/%Y')} · {count} contribuições"
        items.append(f"<g><title>{caption}</title>{''.join(shapes)}</g>")
    return "".join(items)


def audit_panel(audit):
    stamp = date.fromisoformat(audit["date"]).strftime("%d/%m/%Y")
    items = [
        label(9, 19, "rocket", "Lighthouse · Portfolio Hub"),
        label(9, 38, "link", f"Auditoria local · desktop · {stamp}", MUTED, 11),
    ]
    for index, (key, name) in enumerate((
        ("performance", "Desempenho"), ("accessibility", "Acessibilidade"), ("best-practices", "Boas práticas"), ("seo", "SEO"),
    )):
        x = 51 + index * 106
        score = audit["scores"][key]
        hue = GREEN if score >= 90 else "#d29922" if score >= 50 else "#f85149"
        items.extend([
            f'<circle cx="{x}" cy="69" r="20" fill="#111b21" stroke="#243140" stroke-width="3"/>',
            f'<circle cx="{x}" cy="69" r="20" fill="none" stroke="{hue}" stroke-width="3" pathLength="100" '
            f'stroke-dasharray="{score} 100" stroke-linecap="round" transform="rotate(-90 {x} 69)"/>',
            text(x, 73, score, 12, hue, 700, "middle"),
            text(x, 105, name, 11, MUTED, anchor="middle"),
        ])
    return "".join(items)


def details_panel(data, extras):
    calendar = data["calendar"]
    total = sum(count for count, _ in calendar.values())
    active_days = sum(count > 0 for count, _ in calendar.values())
    daily = f"{total / len(calendar):.2f}".replace(".", ",")
    items = [
        audit_panel(extras["audit"]),
        label(9, 137, "calendar", "Calendário de contribuições"),
        isometric(calendar),
        label(263, 161, "chart", f"{total} contribuições", MUTED, 12),
        label(263, 182, "calendar", f"{active_days} dias ativos", MUTED, 12),
        label(263, 203, "clock", f"{daily} por dia em média", MUTED, 11),
        text(13, 281, "Últimas 52 semanas", 10, MUTED),
        label(9, 312, "folder", "Projetos em destaque"),
        label(10, 335, "repos", "Portfolio Hub", TEXT, 11),
        text(30, 351, "24 cartuchos em cinco épocas · 2 executáveis", 10, MUTED),
        label(10, 375, "repos", "ClusterGuard-SCADA", TEXT, 11),
        text(30, 391, "Monitoramento de perfis de tráfego industrial", 10, MUTED),
        text(210, 418, "Linguagens mais usadas", 12, BLUE, 600, "middle"),
    ]
    languages = Counter(data["languages"])
    ranked = languages.most_common()
    if len(ranked) > 8:
        ranked = ranked[:7] + [("Outras", sum(count for _, count in ranked[7:]))]
    code_bytes = languages.total()
    x = 10
    for index, (language, byte_count) in enumerate(ranked):
        share = byte_count / code_bytes
        color = LANGUAGE_COLORS.get(language, "#8b949e")
        width = 406 * share
        caption = f"{language}: {share:.1%} dos bytes".replace(".", ",")
        items.append(f"<g><title>{escape(caption)}</title>{rect(round(x, 3), 429, round(width, 3), 7, color, 1)}</g>")
        x += width
        legend_x = 10 + (index % 4) * 103
        y = 455 + (index // 4) * 19
        items += [
            f'<circle cx="{legend_x + 4}" cy="{y - 4}" r="3.2" fill="{color}"/>',
            text(legend_x + 13, y, language, 10, MUTED),
        ]
    stamp = date.fromisoformat(data["date"]).strftime("%d/%m/%Y")
    items.append(text(10, 505, f"Repos próprios sem forks · dados do GitHub de {stamp}", 10, MUTED))
    return "".join(items)


def graphic(data, extras, mobile):
    width, height = (430, 1060) if mobile else (874, 520)
    offset_x, offset_y = (0, 540) if mobile else (444, 0)
    description = (
        f"{data['repos']} repositórios públicos e {data['followers']} seguidores. "
        "Histograma de commits, indicadores reais do Lighthouse, calendário isométrico e linguagens mais usadas."
    )
    header = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        'role="img" aria-labelledby="title desc">\n'
        f'<title>Atividade pública no GitHub</title><desc>{description}</desc>\n'
        '<g font-family="system-ui,Segoe UI,DejaVu Sans,sans-serif">\n'
    )
    return (
        header + rect(0, 0, width, height, "#0d1117") +
        f'<g>{summary_panel(data, extras)}</g>\n'
        f'<g transform="translate({offset_x} {offset_y})">{details_panel(data, extras)}</g>\n</g></svg>\n'
    )


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--cache", type=Path, help="Use a saved snapshot instead of making HTTP requests")
    args.add_argument("--write-cache", type=Path, help="Save the fetched public snapshot for offline rendering")
    options = args.parse_args()
    data = json.loads(options.cache.read_text()) if options.cache else fetch()
    if options.write_cache:
        options.write_cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    extras = json.loads(Path(__file__).with_name("dashboard_extras.json").read_text(encoding="utf-8"))
    for mobile, name in ((False, "github-metrics.svg"), (True, "github-metrics-mobile.svg")):
        output = PROFILE_PATH / "assets" / name
        output.write_text(graphic(data, extras, mobile), encoding="utf-8")


if __name__ == "__main__":
    main()

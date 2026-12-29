import datetime as dt
import json
import os
import urllib.request

USER = os.environ.get("PROFILE_USER", "Elafifiyoussef")
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "light": dict(bg="#ffffff", border="#d1d9e0", text="#1f2328", muted="#59636e", bar="#2da44e", peak="#116329", empty="#eff2f5"),
    "dark": dict(bg="#0d1117", border="#3d444d", text="#f0f6fc", muted="#9198a1", bar="#2ea043", peak="#56d364", empty="#151b23"),
}


def graphql(query, variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def fetch_days():
    years = graphql("query($u:String!){user(login:$u){contributionsCollection{contributionYears}}}", {"u": USER})
    query = """query($u:String!,$from:DateTime!,$to:DateTime!){user(login:$u){contributionsCollection(from:$from,to:$to){
        contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    now = dt.datetime.now(dt.timezone.utc)
    days = {}
    for year in years["contributionsCollection"]["contributionYears"]:
        end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        data = graphql(query, {"u": USER, "from": f"{year}-01-01T00:00:00Z", "to": end.isoformat()})
        for week in data["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                date = dt.date.fromisoformat(day["date"])
                if date <= now.date():
                    days[date] = day["contributionCount"]
    return dict(sorted(days.items()))


def streaks(days):
    best = run = (0, None, None)
    for date, count in days.items():
        run = (run[0] + 1, run[1] or date, date) if count else (0, None, None)
        best = max(best, run, key=lambda s: s[0])
    values = list(days.items())
    if values and not values[-1][1]:
        values.pop()
    current = (0, None, None)
    for date, count in reversed(values):
        if not count:
            break
        current = (current[0] + 1, date, current[2] or date)
    return current, best


def short(date):
    return f"{date:%b} {date.day}"


def summarize(days):
    current, best = streaks(days)
    first = next((d for d, c in days.items() if c), None)
    return dict(
        total=sum(days.values()),
        since=f"Since {short(first)}, {first.year}" if first else "No activity yet",
        current=current[0],
        current_range=f"{short(current[1])} – {short(current[2])}" if current[0] else "No active streak",
        longest=best[0],
        longest_range=f"{short(best[1])} – {short(best[2])}" if best[0] else "—",
        recent=list(days.items())[-31:],
    )


def render(stats, theme):
    c = THEMES[theme]
    recent = stats["recent"]
    counts = [n for _, n in recent]
    top = max(counts + [1])
    step = 10 if top <= 50 else 10 ** (len(str(top)) - 1)
    ceiling = (top // step + 1) * step
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="846" height="360" viewBox="0 0 846 360" font-family="{FONT}">',
        "<title>GitHub contribution activity</title>",
    ]

    def rect(x, y, w, h, fill, stroke="none", r=6):
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" stroke="{stroke}"/>')

    def text(x, y, value, size=12, fill=c["muted"], weight=400, anchor="start"):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{value}</text>')

    tiles = [
        ("Total contributions", f"{stats['total']:,}", stats["since"]),
        ("Current streak", f"{stats['current']} days", stats["current_range"]),
        ("Longest streak", f"{stats['longest']} days", stats["longest_range"]),
    ]
    for i, (label, value, note) in enumerate(tiles):
        x = 0.5 + i * 285
        rect(x, 0.5, 275, 92, c["bg"], c["border"])
        text(x + 16, 27, label)
        text(x + 16, 57, value, 24, c["text"], 600)
        text(x + 16, 79, note)

    rect(0.5, 104.5, 845, 255, c["bg"], c["border"])
    text(16, 130, "Last 31 days", 14, c["text"], 600)
    active = sum(1 for n in counts if n)
    text(830, 130, f"{sum(counts):,} contributions · {active} active days · best day {max(counts)}", anchor="end")
    left, base, height = 48, 328, 172
    for k in range(3):
        y = base - height * k / 2
        out.append(f'<line x1="{left}" x2="830" y1="{y}" y2="{y}" stroke="{c["border"]}" stroke-width="1"/>')
        text(left - 10, y + 4, ceiling * k // 2, 11, anchor="end")
    slot = (830 - left) / len(recent)
    for i, (date, n) in enumerate(recent):
        x = left + i * slot + 4
        h = max(height * n / ceiling, 3)
        rect(x, base - h, slot - 8, h, (c["peak"] if n == top else c["bar"]) if n else c["empty"], r=2)
        text(x + (slot - 8) / 2, base - h - 5, n, 10, anchor="middle")
        if (len(recent) - 1 - i) % 5 == 0:
            text(x + (slot - 8) / 2, 347, short(date), 11, anchor="middle")
    out.append("</svg>")
    return "\n".join(out)


def write(stats):
    os.makedirs("assets", exist_ok=True)
    for theme in THEMES:
        with open(f"assets/activity-{theme}.svg", "w", encoding="utf-8") as file:
            file.write(render(stats, theme))


if __name__ == "__main__":
    write(summarize(fetch_days()))
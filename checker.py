import json, os, re, html, urllib.request, urllib.robotparser, urllib.parse, datetime
import xml.etree.ElementTree as ET

UA = "DropClock/1.0 (personal checker)"
NBA = "https://beebom.com/nba-2k27-locker-codes/"
FC = "https://fifauteam.com/fc-27-schedule/"
NEWS = "https://www.operationsports.com/feed/"
MADDEN = "https://www.ea.com/games/madden-nfl/madden-nfl-27/news"
CFB = "https://www.ea.com/games/ea-sports-college-football/college-football-27/news"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")

def allowed(url):
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(get(urllib.parse.urljoin(url, "/robots.txt")).splitlines())
    return robots.can_fetch(UA, url)

def text(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())

def nba(page):
    active = re.split(r"<h[23][^>]*>(?:(?!</h).)*?Expired", page, flags=re.S)[0]
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", active, re.S):
        m = re.match(r"([A-Z0-9]+(?:-[A-Z0-9]+)+)\s*:\s*(.+)", text(li))
        if m:
            reward = re.sub(r"\s*(\(\W*NEW\W*\)|Copy)", "", m[2]).strip()
            out.append(("NBA 2K27 code", f"{m[1]}: {reward}", NBA))
    return out

def fc(page):
    out, date = [], ""
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        line = text(row)
        if re.fullmatch(r"\d\d/\d\d", line):
            date = line
        elif date and re.match(r"\d\d:\d\d", line):
            out.append(("FC 27", f"{date} {line} (UK time)", FC))
    return out[:25]

def ea(page, game, base):
    out, done = [], set()
    path = urllib.parse.urlparse(base).path + "/"
    for href, inner in re.findall(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>', page, re.S):
        url = urllib.parse.urljoin(base, html.unescape(href))
        title = re.sub(r"^(News Article|Game Updates) ", "", text(inner))
        if path in url and title and url not in done and "Top 25" not in title:
            done.add(url)
            out.append((game, title, url))
    return out[:12]

def news(feed):
    games = {"Madden 27": r"madden (nfl )?27", "College Football 27": r"college football 27",
             "NBA 2K27": r"nba 2k27", "FC 27": r"\bfc ?27"}
    out = []
    for item in ET.fromstring(feed.strip()).iter("item"):
        title, link = item.findtext("title", ""), item.findtext("link", "")
        if title:
            out += [(g, title, link) for g, p in games.items() if re.search(p, title, re.I)]
    return out

def main():
    try:
        old = json.load(open("data.json"))
    except (OSError, ValueError):
        old = {"items": [], "seen": []}
    items, status, new = [], {}, []
    seen = set(old["seen"])
    for name, url, parse in [("NBA codes", NBA, nba), ("FC schedule", FC, fc), ("Game news", NEWS, news),
            ("Madden news", MADDEN, lambda p: ea(p, "Madden 27", MADDEN)),
            ("College Football news", CFB, lambda p: ea(p, "College Football 27", CFB))]:
        try:
            if not allowed(url):
                raise RuntimeError("site does not allow automated access")
            found = parse(get(url))
            status[name] = f"OK, {len(found)} items"
        except Exception as e:
            found = []
            status[name] = f"Failed: {e}"
        if not found:  # keep the last good results
            found = [tuple(i["v"]) for i in old["items"] if i["source"] == name]
        for v in found:
            items.append({"source": name, "v": list(v)})
            key = v[0] + "|" + v[1]
            if key not in seen:
                seen.add(key)
                new.append(v)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    topic = os.environ.get("NTFY_TOPIC")
    if topic and new:
        body = "\n".join(f"{g}: {t}" for g, t, _ in new[:10])
        if len(new) > 10:
            body += f"\nand {len(new) - 10} more on Drop Clock"
        urllib.request.urlopen(urllib.request.Request(
            "https://ntfy.sh/" + topic, data=body.encode(), headers={"Title": "Drop Clock"}), timeout=30)
    json.dump({"checked": now, "status": status, "items": items, "seen": sorted(seen)[-1000:]},
              open("data.json", "w"), indent=1)
    print(status)

if __name__ == "__main__":
    main()

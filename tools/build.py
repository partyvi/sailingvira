"""Build the static site from content/ into site/.

Usage: python3 tools/build.py [repo_dir]

Pages:
  /                 English home        /ua/              Ukrainian home
  /<project>/       English project     /ua/<project>/    Ukrainian project
plus sitemap.xml, robots.txt, 404.html and assets/.

All links between pages are relative, so the site works both at
https://sailingvira.com/ and at a GitHub Pages sub-path.

Story body format: see CLAUDE.md.
"""
import glob, hashlib, html, json, os, re, shutil, sys
import yaml, markdown

B = sys.argv[1] if len(sys.argv) > 1 else "."
OUT = f"{B}/site"
LANGS = ["en", "ua"]
HTML_LANG = {"en": "en", "ua": "uk"}  # ISO code for Ukrainian is "uk"; folders and URLs use "ua"

UI = {
    "en": {"all": "All projects", "prev": "Previous", "next": "Next", "photos": "photos", "posts": "diary posts",
           "days": "work days", "years": "Texas", "projects": "projects", "day": "Day", "diary": "Diary",
           "page": "Story page", "story_page": "Story page", "open": "Open photo", "close": "Close",
           "blog": "Diary on Blogger", "risk": "Shared for information only. Use at your own risk.", "disc": "Disclaimer", "ck_text": "This site uses Google Analytics cookies to count visitors. Nothing is set until you agree.", "ck_yes": "Accept", "ck_no": "Decline", "ck_set": "Cookie settings", "fb_text": "Questions, corrections or ideas about this page?", "fb_btn": "Write to me", "fb_about": "About the page:", "missing": "", "notfound": "Page not found",
           "notfound_text": "This page does not exist. Go to all projects.",
           "months": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]},
    "ua": {"all": "Усі проєкти", "prev": "Попередній", "next": "Наступний", "photos": "фото", "posts": "записів у щоденнику",
           "days": "робочих днів", "years": "Техас", "projects": "проєкти", "day": "День", "diary": "Щоденник",
           "page": "Сторінка", "story_page": "Сторінка історії", "open": "Відкрити фото", "close": "Закрити",
           "blog": "Щоденник на Blogger", "risk": "Лише для інформації. Використовуйте на власний ризик.", "disc": "Застереження", "ck_text": "Цей сайт використовує cookie Google Analytics, щоб рахувати відвідувачів. Нічого не зберігається, доки ви не погодитеся.", "ck_yes": "Погоджуюсь", "ck_no": "Відмовитись", "ck_set": "Налаштування cookie", "fb_text": "Питання, виправлення чи ідеї щодо цієї сторінки?", "fb_btn": "Напишіть мені", "fb_about": "Про сторінку:",
           "missing": "Український переклад цієї історії ще готується. Поки що текст англійською.",
           "notfound": "Сторінку не знайдено", "notfound_text": "Такої сторінки немає. Перейдіть до всіх проєктів.",
           "months": ["січ", "лют", "бер", "кві", "тра", "чер", "лип", "сер", "вер", "жов", "лис", "гру"]},
}

# ---------------------------------------------------------------- data
site = yaml.safe_load(open(f"{B}/content/site.yml", encoding="utf-8"))
BASE = site["base_url"].rstrip("/")
sec = json.load(open(f"{B}/data/sections.json"))
POSTS = {}  # diary url -> (date, title, is_page)
for v in sec.values():
    POSTS.setdefault(v["url"], (v["date"], v["ptitle"].strip(), v["kind"] == "page"))

IMG = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*$")
SRC = re.compile(r"^(Diary|Story page):\s*(.*)$")
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
VIDEO = re.compile(r"^Video:\s*\[([^\]]*)\]\((\S*(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/shorts/)([\w-]{11})\S*)\)\s*$")
CARD = re.compile(r"^Card:\s*\[([^\]]+)\]\(([^)\s]+)\)\s*(?:\|\s*(.*))?$")
PAIR = re.compile(r"^Was/now:\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*(?:\|\s*(.*))?$")
ITEM = re.compile(r"^Item:\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*\[([^\]]+)\]\(([^)\s]+)\)\s*(?:\|\s*([^|]*))?(?:\|\s*(\S*))?\s*$")
ITEM_UI = {"en": ("Story", "Download", "Files coming soon"), "ua": ("Історія", "Завантажити", "Файли скоро")}
PAIR_UI = {"en": ("Was", "Now"), "ua": ("Було", "Стало")}
esc = html.escape


def size(url, s):
    """Blogger photo URL at another size (s1600 = big, w600 = grid)."""
    url = re.sub(r"/[swh]\d+[^/]*/([^/]+)$", rf"/{s}/\1", url)
    return re.sub(r"=[swh]\d+[^/]*$", f"={s}", url)


def daynums(t):
    out = []
    for m in re.finditer(r"Days?\s*#?\s*(\d{1,3})(?![\d/])((?:\s*[-,]\s*\d{1,3}(?![\d/]))*)", t):
        out.append(int(m.group(1)))
        out += [int(x) for x in re.findall(r"\d{1,3}", m.group(2))]
    return out


def inline(text):
    def short(m):  # bare URL -> short link text
        u = m.group(1); t = re.sub(r"^https?://(www\.)?", "", u)
        return f"[{t[:48] + '…' if len(t) > 52 else t}]({u})"
    text = re.sub(r"(?<![(<\"\]])(https?://[^\s<)]+[^\s<).,;])", short, text)
    h = markdown.markdown(text)
    h = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', h)
    return re.sub(r"^<p>(.*)</p>$", r"\1", h, flags=re.S)


def read_md(path):
    txt = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", txt, re.S)
    return (yaml.safe_load(m.group(1)) or {}, m.group(2)) if m else ({}, txt)


def parse_body(body):
    """Body -> (intro blocks, chapters). Blocks: {"p"}, {"h3"} (### line), {"video"} (Video: line), {"ul"}, {"g": [urls], "src": [links]}."""
    intro, chapters, cur, para = [], [], None, []

    def target():
        return cur["blocks"] if cur else intro

    def flush():
        if para:
            target().append({"p": inline(" ".join(para))}); para.clear()

    for raw in body.split("\n"):
        ln = raw.strip()
        if not ln:
            flush(); continue
        if ln.startswith("## "):
            flush(); cur = {"h": ln[3:].strip(), "blocks": [], "links": []}; chapters.append(cur); continue
        if ln.startswith("### "):  # a small heading inside a chapter
            flush(); target().append({"h3": inline(ln[4:].strip())}); continue
        m = IMG.match(ln)
        if m:
            flush(); t = target()
            if not (t and "g" in t[-1] and not t[-1]["src"]):
                t.append({"g": [], "src": []})
            t[-1]["g"].append((m.group(2), m.group(1).strip())); continue
        m = VIDEO.match(ln)
        if m:  # Video: [title](YouTube link) -> the video plays in the page
            flush(); target().append({"video": (m.group(1).strip(), m.group(3))}); continue
        m = SRC.match(ln)
        if m:
            flush()
            links = [{"label": a, "url": u, "page": m.group(1) == "Story page"} for a, u in LINK.findall(m.group(2))]
            t = target()
            if t and "g" in t[-1] and not t[-1]["src"]:
                t[-1]["src"] = links
            else:
                t.append({"g": [], "src": links})
            if cur:
                cur["links"] += [l["url"] for l in links]
            continue
        if ln.startswith("|"):
            flush(); t = target()
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            if not (t and "table" in t[-1]):
                t.append({"table": []})
            t[-1]["table"].append([inline(c) for c in cells]); continue
        m = CARD.match(ln)
        if m:
            flush(); t = target()
            if not (t and "cards" in t[-1]):
                t.append({"cards": []})
            t[-1]["cards"].append((m.group(1), m.group(2), inline(m.group(3) or ""))); continue
        if ln in ("[videos]", "[contact form]", "[photo upload]"):
            flush(); target().append({"special": ln.strip("[]")}); continue
        m = ITEM.match(ln)
        if m:
            flush(); t = target()
            if not (t and "items" in t[-1]):
                t.append({"items": []})
            t[-1]["items"].append(m.groups()); continue
        m = PAIR.match(ln)
        if m:
            flush(); t = target()
            if not (t and "pairs" in t[-1]):
                t.append({"pairs": []})
            t[-1]["pairs"].append((m.group(2), m.group(1), m.group(4), m.group(3), inline(m.group(5) or ""))); continue
        if ln.startswith("- "):
            flush(); t = target()
            if not (t and "ul" in t[-1]):
                t.append({"ul": []})
            t[-1]["ul"].append(inline(ln[2:])); continue
        para.append(ln)
    flush()
    return intro, chapters


def load_projects(lang):
    d = f"{B}/content/{lang}/projects"
    out = {}
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".md"):
            meta, body = read_md(f"{d}/{fn}")
            intro, chapters = parse_body(body)
            out[fn[:-3]] = {"meta": meta, "intro": intro, "chapters": chapters}
    return out


def load_pages(lang):
    """Site pages (The Boat, Workshop, ...): content/<lang>/pages/<id>.md with title, description, slug, tab."""
    d, out = f"{B}/content/{lang}/pages", {}
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".md"):
                meta, body = read_md(f"{d}/{fn}")
                intro, chapters = parse_body(body)
                out[fn[:-3]] = {"meta": meta, "intro": intro, "chapters": chapters}
    return out


PG = {lang: load_pages(lang) for lang in ["en", "ua"]}

sections = sorted(yaml.safe_load(open(f"{B}/content/sections.yml", encoding="utf-8")), key=lambda s: s["order"])
P = {lang: load_projects(lang) for lang in LANGS}
EN = P["en"]
order = []  # project ids in site order
for s in sections:
    order += [pid for pid, p in sorted(EN.items(), key=lambda x: x[1]["meta"].get("order", 99))
              if p["meta"].get("section") == s["id"]]


# ---------------------------------------------------------------- helpers
UPDATED = {"en": "Last updated", "ua": "Оновлено"}
MONTHS_FULL = {"en": ["January", "February", "March", "April", "May", "June", "July", "August",
                      "September", "October", "November", "December"],
               "ua": ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня",
                      "вересня", "жовтня", "листопада", "грудня"]}


def fmt_full(d, lang):
    return f"{int(d[8:10])} {MONTHS_FULL[lang][int(d[5:7]) - 1]} {d[:4]}"


def fmt(d, lang):
    return f"{int(d[8:])} {UI[lang]['months'][int(d[5:7]) - 1]} {d[:4]}"


def span(a, b, lang):
    if not a:
        return ""
    if a == b:
        return fmt(a, lang)
    if a[:7] == b[:7]:
        return f"{int(a[8:])}–{fmt(b, lang)}"
    if a[:4] == b[:4]:
        return f"{fmt(a, lang)[:-5]} – {fmt(b, lang)}"
    return f"{fmt(a, lang)} – {fmt(b, lang)}"


def month_span(a, b, lang):
    f = lambda d: f"{UI[lang]['months'][int(d[5:7]) - 1]} {d[:4]}"
    return f(a) if f(a) == f(b) else f"{f(a)} – {f(b)}"


def url_of(lang, pid=None):
    """Site-relative path, e.g. 'uk/fuel/'."""
    return ("ua/" if lang == "ua" else "") + (f"{pid}/" if pid else "")


def text(v, lang):
    if isinstance(v, dict):
        return v.get(lang) or v.get("en") or ""
    return v or ""


def project(pid, lang):
    """Project in this language, falling back to English. Returns (data, translated?)."""
    p = P[lang].get(pid)
    if p and p["chapters"]:
        en_meta = EN[pid]["meta"]
        meta = {**en_meta, **{k: v for k, v in p["meta"].items() if v}}
        return {**p, "meta": meta}, True
    return EN[pid], lang == "en"


def photos_of(p):
    return [u for c in p["chapters"] for b in c["blocks"] if "g" in b for u, _ in b["g"]]


def chapter_info(c):
    info = [POSTS[u] for u in c["links"] if u in POSTS]
    dates = sorted(d for d, _, _ in info)
    days = sorted({n for _, t, page in info if not page for n in daynums(t)})
    return (dates[0], dates[-1]) if dates else (None, None), days


def src_html(links, lang):
    out = []
    for l in links:
        known = POSTS.get(l["url"])
        if l["page"]:
            label = f"{UI[lang]['story_page']} · {esc(l['label'])}"
        else:
            label = f"{UI[lang]['diary']} · {fmt(known[0], lang) if known else esc(l['label'])}"
        out.append(f'<a href="{esc(l["url"])}" target="_blank" rel="noopener">{label} ↗</a>')
    return '<div class="src mono">' + "".join(out) + "</div>"


def youtube_videos():
    """Latest videos of the channel in site.yml, read from YouTube at build time.
    YouTube's feed sometimes answers 404 for a while, so: try the channel feed and the uploads
    playlist feed a few times; if both fail, reuse the list from the live site (videos.json),
    so one bad answer never empties the Videos page."""
    import time, urllib.request, xml.etree.ElementTree as ET
    url = site.get("youtube_url", "")
    if not url:
        return []
    def get(u):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}), timeout=15).read().decode("utf-8", "replace")
        except Exception as e:
            raise RuntimeError(f"{u}: {e}") from None
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    err = None

    key, cid0 = os.environ.get("YOUTUBE_API_KEY", ""), site.get("youtube_channel_id", "")
    if key and cid0:  # official YouTube Data API (key in the GitHub secret SAILINGVIRAYOUTUBE)
        try:
            import urllib.parse
            q = urllib.parse.urlencode({"part": "snippet", "playlistId": "UU" + cid0[2:], "maxResults": 50, "key": key})
            data = json.loads(urllib.request.urlopen(f"https://www.googleapis.com/youtube/v3/playlistItems?{q}", timeout=20).read())
            vids = [{"id": i["snippet"]["resourceId"]["videoId"], "title": i["snippet"]["title"],
                     "date": i["snippet"]["publishedAt"][:10]} for i in data.get("items", [])
                    if i["snippet"].get("resourceId", {}).get("kind") == "youtube#video"]
            vids.sort(key=lambda v: v["date"], reverse=True)
            try:  # the filming date, where the video has one set on YouTube (recordingDetails)
                for i in range(0, len(vids), 50):
                    q = urllib.parse.urlencode({"part": "recordingDetails", "id": ",".join(v["id"] for v in vids[i:i + 50]), "key": key})
                    rec = {x["id"]: (x.get("recordingDetails") or {}).get("recordingDate", "")[:10]
                           for x in json.loads(urllib.request.urlopen(f"https://www.googleapis.com/youtube/v3/videos?{q}", timeout=20).read()).get("items", [])}
                    for v in vids[i:i + 50]:
                        if rec.get(v["id"]):
                            v["recorded"] = rec[v["id"]]
            except Exception as e:
                print(f"Videos: no recording dates ({type(e).__name__})")
            if vids:
                print(f"Videos: {len(vids)} from the YouTube API")
                return vids
        except Exception as e:  # never print the request URL: it contains the key
            err = f"YouTube API: {type(e).__name__} {getattr(e, 'code', '')}"
            print(f"Videos: {err}")

    def from_page():
        """The channel's Videos tab (ytInitialData). Dates there are relative ("3 weeks ago")."""
        import datetime
        page = get(url.rstrip("/") + "/videos?hl=en&gl=US")
        today, out, seen = datetime.date.today(), [], set()
        days = {"second": 0, "minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}
        for m in re.finditer(r'"videoRenderer":\{"videoId":"([\w-]{11})"', page):
            vid, chunk = m.group(1), page[m.end():m.end() + 6000]
            t = re.search(r'"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"', chunk)
            if vid in seen or not t:
                continue
            seen.add(vid)
            ago = re.search(r'"publishedTimeText":\{"simpleText":"(?:Streamed )?(\d+) (second|minute|hour|day|week|month|year)', chunk)
            d = today - datetime.timedelta(days=int(ago.group(1)) * days[ago.group(2)]) if ago else today
            out.append({"id": vid, "title": json.loads(f'"{t.group(1)}"'), "date": d.isoformat()})
        for m in re.finditer(r'"lockupViewModel":\{"contentImage".{0,4000}?"contentId":"([\w-]{11})"', page):
            vid, chunk = m.group(1), page[m.start():m.end() + 8000]
            t = re.search(r'"title":\{"content":"((?:[^"\\]|\\.)*)"', chunk)
            if vid in seen or not t:
                continue
            seen.add(vid)
            ago = re.search(r'"content":"(?:Streamed )?(\d+) (second|minute|hour|day|week|month|year)s? ago"', chunk)
            d = today - datetime.timedelta(days=int(ago.group(1)) * days[ago.group(2)]) if ago else today
            out.append({"id": vid, "title": json.loads(f'"{t.group(1)}"'), "date": d.isoformat()})
        return out

    for attempt in range(2):
        try:
            cid = site.get("youtube_channel_id") or re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', get(url)).group(1)
            for feed in (f"channel_id={cid}", f"playlist_id=UU{cid[2:]}"):
                try:
                    root = ET.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?{feed}"))
                    vids = [{"id": e.find("yt:videoId", ns).text, "title": e.find("a:title", ns).text,
                             "date": e.find("a:published", ns).text[:10]} for e in root.findall("a:entry", ns)]
                    if vids:
                        return vids
                except Exception as e:
                    err = e
        except Exception as e:
            err = e
        try:
            vids = from_page()
            if vids:
                print(f"Videos: {len(vids)} read from the channel page (the feed failed: {err})")
                return vids
        except Exception as e:
            err = e
        time.sleep(3)
    print(f"YouTube videos not loaded: {err}")
    live = site.get("live_url", "")
    if live:
        try:
            vids = json.loads(get(live.rstrip("/") + "/videos.json"))
            print(f"Videos: reused {len(vids)} from the live site")
            return vids
        except Exception as e:
            print(f"Videos: no saved list on the live site either ({e})")
    return []


MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def filmed_dates(videos):
    """When each video was filmed, not uploaded: the date set on YouTube; else the diary day it sits after
    in a story; else a date in its title ("November 10, 2026", "2025 April"); else the upload date."""
    story = {}  # video id -> date of the diary day above it in a story
    for path in sorted(glob.glob(f"{B}/content/en/projects/*.md")):
        last = None
        for line in open(path, encoding="utf-8"):
            if line.startswith("## "):
                last = None
            m = re.match(r"Diary:\s*\[[^\]]*\]\(([^)\s]+)\)", line)
            if m and m.group(1) in POSTS:
                last = POSTS[m.group(1)][0]
            v = VIDEO.match(line.strip())
            if v and last:
                story.setdefault(v.group(3), last)
    mon = "|".join(MONTHS)
    def from_title(t):
        t = (t or "").lower()
        m = re.search(rf"({mon})\s+(\d{{1,2}}),?\s+(20\d\d)", t)
        if m:
            return f"{m.group(3)}-{MONTHS.index(m.group(1)) + 1:02d}-{int(m.group(2)):02d}"
        m = re.search(rf"(20\d\d)\s+({mon})|({mon})\s+(20\d\d)", t)
        if m:
            y, mo = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
            return f"{y}-{MONTHS.index(mo) + 1:02d}-15"
        return ""
    src = {"YouTube": 0, "story": 0, "title": 0, "upload": 0}
    for v in videos:
        for k, d in (("YouTube", v.get("recorded")), ("story", story.get(v["id"])), ("title", from_title(v.get("title"))), ("upload", v["date"])):
            if d:
                v["filmed"] = d
                src[k] += 1
                break
    if videos:
        print("Videos: filming dates from " + ", ".join(f"{k} {n}" for k, n in src.items()))
    videos.sort(key=lambda v: v["filmed"], reverse=True)
    return videos


VIDEOS = filmed_dates(youtube_videos())
FORM_UI = {"en": {"name": "Your name", "email": "Your email (so I can answer)", "msg": "Message", "send": "Send", "subject": "new message from the site", "sending": "Sending…", "ok": "Thank you! Your message was sent. I'll answer as soon as I can.", "err": "Sorry, the message could not be sent", "retry": "Please try again later.",
                  "off": "The contact form opens soon. Until then, leave a comment on any diary post."},
           "ua": {"name": "Ваше ім'я", "email": "Ваш email (щоб я міг відповісти)", "msg": "Повідомлення", "send": "Надіслати", "subject": "нове повідомлення з сайту (UA)", "sending": "Надсилаю…", "ok": "Дякую! Повідомлення надіслано. Відповім, щойно зможу.", "err": "Вибачте, повідомлення не вдалося надіслати", "retry": "Спробуйте, будь ласка, пізніше.",
                  "off": "Форма зв'язку скоро запрацює. А поки залиште коментар під будь-яким записом щоденника."}}


PHOTO_UI = {"en": {"pick": "Choose photos or videos", "name": "Your name", "email": "Your email (optional, so I can thank you)",
                    "note": "Where and when? Which boat is yours? (optional)", "send": "Upload", "sending": "Uploading {i} of {n}…",
                    "ok": "Thank you! {n} file(s) received. You made my day!", "err": "Sorry, the upload failed", "big": "is over 30 MB, please email it instead",
                    "none": "Choose at least one photo or video.", "off": "Uploads open soon. Until then, please email the photos."},
            "ua": {"pick": "Виберіть фото або відео", "name": "Ваше ім'я", "email": "Ваш email (необов'язково, щоб я міг подякувати)",
                    "note": "Де і коли? Яка яхта ваша? (необов'язково)", "send": "Завантажити", "sending": "Завантажую {i} з {n}…",
                    "ok": "Дякую! Отримано файлів: {n}. Ви зробили мій день!", "err": "Вибачте, завантаження не вдалося", "big": "більший за 30 МБ, надішліть його, будь ласка, поштою",
                    "none": "Виберіть хоча б одне фото чи відео.", "off": "Завантаження скоро запрацює. А поки надсилайте фото поштою."}}


def special_html(kind, lang):
    if kind == "videos":
        yt = esc(site.get("youtube_url", ""))
        if not VIDEOS:
            cid = site.get("youtube_channel_id", "")
            player = (f'<div style="position:relative;aspect-ratio:16/9;max-width:960px;margin:0 0 1rem">'
                      f'<iframe src="https://www.youtube-nocookie.com/embed/videoseries?list=UU{esc(cid[2:])}" title="YouTube @sailingvira" '
                      f'style="position:absolute;inset:0;width:100%;height:100%;border:0" loading="lazy" '
                      f'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" allowfullscreen></iframe></div>') if cid else ""
            return player + f'<p><a class="dl" href="{yt}" target="_blank" rel="noopener">YouTube @sailingvira ↗</a></p>'
        return '<div class="items vids">' + "".join(
            f'<a class="item" href="https://www.youtube.com/watch?v={esc(v["id"])}" target="_blank" rel="noopener">'
            f'<span class="ph" style="background-image:url(\'https://i.ytimg.com/vi/{esc(v["id"])}/hqdefault.jpg\')"><b>▶</b></span>'
            f'<span class="tx"><h3>{esc(v["title"])}</h3><span class="mono">{fmt(v.get("filmed") or v["date"], lang)}</span></span></a>'
            for v in VIDEOS) + f'</div><p><a class="dl" href="{yt}" target="_blank" rel="noopener">YouTube @sailingvira ↗</a></p>'
    if kind == "photo upload":
        f, action = PHOTO_UI[lang], site.get("photo_upload", "")
        if not action:
            return f'<p class="pending">{f["off"]}</p>'
        msgs = json.dumps(f, ensure_ascii=False)
        return (f'<form class="cform" id="pform" action="{esc(action)}">'
                f'<input name="website" style="display:none" tabindex="-1" autocomplete="off">'
                f'<label for="pf-files">{f["pick"]}</label><input id="pf-files" type="file" accept="image/*,video/*" multiple required>'
                f'<label for="pf-name">{f["name"]}</label><input id="pf-name" name="name" autocomplete="name">'
                f'<label for="pf-email">{f["email"]}</label><input id="pf-email" name="email" type="email" autocomplete="email">'
                f'<label for="pf-note">{f["note"]}</label><textarea id="pf-note" name="note" rows="3"></textarea>'
                f'<button type="submit">{f["send"]}</button><p class="cf-status" id="pf-status" role="status" hidden></p></form>'
                "<script>(function(){var M=" + msgs + ",fm=document.getElementById('pform'),st=document.getElementById('pf-status'),"
                "bt=fm.querySelector('button'),fi=document.getElementById('pf-files');"
                "function say(t,c){st.textContent=t;st.className='cf-status '+(c||'');st.hidden=false}"
                "function b64(f){return new Promise(function(ok,no){var r=new FileReader();r.onload=function(){ok(String(r.result).split(',')[1])};r.onerror=no;r.readAsDataURL(f)})}"
                "fm.addEventListener('submit',async function(e){e.preventDefault();var fs=[].slice.call(fi.files);"
                "if(!fs.length){say(M.none,'bad');return}"
                "var big=fs.filter(function(f){return f.size>30*1024*1024});if(big.length){say(big[0].name+' '+M.big,'bad');return}"
                "bt.disabled=true;var n=fs.length;"
                "try{for(var i=0;i<n;i++){say(M.sending.replace('{i}',i+1).replace('{n}',n));"
                "var d={name:fm.name.value,email:fm.email.value,note:fm.note.value,website:fm.website.value,filename:fs[i].name,mime:fs[i].type||'image/jpeg',data:await b64(fs[i])};"
                "var r=await fetch(fm.action,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},body:JSON.stringify(d)});"
                "var j=await r.json();if(!j.ok)throw new Error(j.error||'HTTP '+r.status)}"
                "say(M.ok.replace('{n}',n),'ok');fm.reset()}catch(x){say(M.err+' ('+x.message+').','bad')}bt.disabled=false})})();</script>")
    if kind == "contact form":
        f, action, key = FORM_UI[lang], site.get("contact_form", ""), site.get("contact_key", "")
        if not action:
            return f'<p class="pending">{f["off"]}</p>'
        msgs = json.dumps({"sending": f["sending"], "ok": f["ok"], "err": f["err"], "retry": f["retry"]}, ensure_ascii=False)
        return (f'<form class="cform" id="cform" action="{esc(action)}" method="POST">'
                f'<input type="hidden" name="access_key" value="{esc(key)}">'
                f'<input type="hidden" name="subject" value="Sailing Vira: {f["subject"]}">'
                f'<input type="hidden" name="from_name" value="Sailing Vira">'
                f'<input type="checkbox" name="botcheck" style="display:none" tabindex="-1" autocomplete="off">'
                f'<p class="cf-about" id="cf-about" hidden>{UI[lang]["fb_about"]} <a id="cf-about-a" href="#"></a></p>'
                f'<input type="hidden" name="page" id="cf-page" value="">'
                f'<label for="cf-name">{f["name"]}</label><input id="cf-name" name="name" required autocomplete="name">'
                f'<label for="cf-email">{f["email"]}</label><input id="cf-email" name="email" type="email" required autocomplete="email">'
                f'<label for="cf-msg">{f["msg"]}</label><textarea id="cf-msg" name="message" rows="7" required></textarea>'
                f'<button type="submit">{f["send"]}</button><p class="cf-status" id="cf-status" role="status" hidden></p></form>'
                "<script>(function(){var M=" + msgs + ",fm=document.getElementById('cform'),st=document.getElementById('cf-status'),"
                "bt=fm.querySelector('button');"
                "var p=new URLSearchParams(location.search).get('from')||'';"
                "if(p.indexOf(" + json.dumps(BASE + "/") + ")===0){document.getElementById('cf-page').value=p;"
                "var a=document.getElementById('cf-about-a');a.href=p;a.textContent=p;document.getElementById('cf-about').hidden=false}"
                "function say(t,c){st.textContent=t;st.className='cf-status '+(c||'');st.hidden=false}"
                "fm.addEventListener('submit',function(e){e.preventDefault();if(!fm.reportValidity())return;"
                "bt.disabled=true;say(M.sending);var ac=new AbortController(),tm=setTimeout(function(){ac.abort()},20000);"
                "var d={};new FormData(fm).forEach(function(v,k){d[k]=v});"
                "fetch(fm.action,{method:'POST',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify(d),signal:ac.signal})"
                ".then(function(r){return r.json().catch(function(){return{success:false,message:'HTTP '+r.status}})})"
                ".then(function(j){clearTimeout(tm);bt.disabled=false;"
                "if(j&&(j.success===true||j.success==='true')){say(M.ok,'ok');fm.reset()}"
                "else say(M.err+(j&&j.message?' ('+j.message+')':'')+'. '+M.retry,'bad')})"
                ".catch(function(x){clearTimeout(tm);bt.disabled=false;say(M.err+' ('+(x.name==='AbortError'?'timeout':x.message)+'). '+M.retry,'bad')})})})();</script>")
    return ""


def blocks_html(blocks, lang, alt, rel=""):
    h = []
    for b in blocks:
        if "table" in b:
            rows = b["table"]
            h.append('<div class="tbl"><table><thead><tr>' + "".join(f"<th>{c}</th>" for c in rows[0]) + "</tr></thead><tbody>"
                     + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows[1:]) + "</tbody></table></div>")
        elif "cards" in b:
            h.append('<div class="lcards">' + "".join(
                f'<a class="lcard" href="{esc(u if re.match(r"https?://", u) else rel + url_of(lang) + u)}"'
                f'{" target=_blank rel=noopener" if re.match(r"https?://", u) else ""}><b>{esc(t)}</b><span>{d}</span><i>→</i></a>'
                for t, u, d in b["cards"]) + "</div>")
        elif "special" in b:
            h.append(special_html(b["special"], lang))
        elif "items" in b:
            st, dl, soon = ITEM_UI[lang]
            cards = []
            for alt_, img, t, u, note, f in b["items"]:
                href = u if re.match(r"https?://", u) else rel + url_of(lang) + u
                btn = (f'<a class="dl" href="{esc(f)}" target="_blank" rel="noopener">{dl} ↓</a>' if f
                       else f'<span class="dl soon">{soon}</span>')
                ph = (f'<a class="ph" href="{esc(f)}" target="_blank" rel="noopener" aria-label="{dl}: {esc(t)}"' if f
                      else f'<a class="ph" href="{esc(href)}" aria-label="{esc(t)}"')
                cards.append(f'<div class="item">{ph} style="background-image:url(\'{esc(size(img, "w600"))}\')"></a>'
                             f'<div class="tx"><h3><a href="{esc(href)}">{esc(t)}</a></h3><p>{inline(note or "")}</p>'
                             f'<div class="act">{btn}<a class="st" href="{esc(href)}">{st} →</a></div></div></div>')
            h.append('<div class="items">' + "".join(cards) + "</div>")
        elif "pairs" in b:
            was, now = PAIR_UI[lang]
            for u1, a1, u2, a2, cap in b["pairs"]:
                fig = lambda u, a, lab: (f'<button data-big="{esc(size(u, "s1600"))}" aria-label="{UI[lang]["open"]}">'
                                         f'<img src="{esc(size(u, "w800"))}" loading="lazy" alt="{esc(a or alt)}"><span>{lab}</span></button>')
                h.append(f'<figure class="pair"><div class="gal pairg">{fig(u1, a1, was)}{fig(u2, a2, now)}</div>'
                         + (f"<figcaption>{cap}</figcaption>" if cap else "") + "</figure>")
        elif "video" in b:
            t, vid = b["video"]
            h.append(f'<figure class="video"><div class="vframe"><iframe src="https://www.youtube-nocookie.com/embed/{vid}" '
                     f'title="{esc(t)}" loading="lazy" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" '
                     f'allowfullscreen></iframe></div>' + (f"<figcaption>{esc(t)}</figcaption>" if t else "") + "</figure>")
        elif "h3" in b:
            h.append(f'<h3 class="sub">{b["h3"]}</h3>')
        elif "p" in b:
            h.append(f"<p>{b['p']}</p>")
        elif "ul" in b:
            h.append("<ul>" + "".join(f"<li>{x}</li>" for x in b["ul"]) + "</ul>")
        else:
            n = len(b["g"])
            if n:
                cls = " n1" if n == 1 else " n2" if n == 2 else ""
                h.append(f'<div class="gal{cls}">' + "".join(
                    f'<button data-big="{esc(size(u, "s1600"))}" aria-label="{UI[lang]["open"]}">'
                    f'<img src="{esc(size(u, "w600"))}" loading="lazy" alt="{esc(a or alt)}"></button>' for u, a in b["g"]) + "</div>")
            if b["src"]:
                h.append(src_html(b["src"], lang))
    return "\n".join(h)


ASSET_V = hashlib.md5((open(f"{B}/tools/assets/style.css", "rb").read() +
                       open(f"{B}/tools/assets/app.js", "rb").read())).hexdigest()[:8]
FONTS = ("https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@500;600;700&family=Source+Serif+4:ital,"
         "opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&family=IBM+Plex+Mono:wght@400;500"
         "&family=Roboto+Condensed:wght@500;600;700&display=swap")


PHOTOS = json.load(open(f"{B}/data/photos.json"))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from site_tabs import TABS  # noqa: E402
TAB = {k: (slug, lab) for k, slug, lab in TABS}


def asset(u, rel):
    """A banner setting: full URL, or a path inside the site."""
    return u if re.match(r"https?://", u or "") else rel + (u or "")


def tab_href(key, lang, rel):
    slug = TAB[key][0]
    return site.get("diary_url") or site["blog_url"] if slug is None else (rel + url_of(lang) + slug or "./")




def feedback_html(lang, slug, rel, path):
    """'Write to me' box at the bottom of every page (not on Contact or 404). The link carries the page address,
    which the contact form sends along with the message."""
    if path == "404.html" or slug == "contact/" or not site.get("contact_form"):
        return ""
    import urllib.parse
    page_url = f"{BASE}/{url_of(lang)}{slug}"
    href = f"{rel}{url_of(lang)}contact/?from=" + urllib.parse.quote(page_url, safe="")
    u = UI[lang]
    return (f'<aside class="fb"><p>{u["fb_text"]}</p>'
            f'<a class="fbbtn" href="{esc(href)}" rel="nofollow">✉ {u["fb_btn"]}</a></aside>')

COFFEE_LEAD = {  # Buy Me a Coffee box text by page (English only, Viktor, Nov 2026)
    "story": ("Enjoyed this story?", "If it saved you some time or money, you can buy me a coffee. "
              "It helps keep the stories and the design files coming."),
    "workshop/": ("Found something useful here?", "These files are free. If one saved you some time or money, "
                  "you can buy me a coffee. It helps me keep designing, testing and sharing."),
    "log": ("Enjoyed the log?", "If you liked sailing along, you can buy me a coffee. "
            "It helps keep Vira sailing and the stories coming."),
}


def coffee_box(kind):
    url = site.get("coffee_url", "")
    if not url:
        return ""
    head, text = COFFEE_LEAD[kind]
    free = "" if kind == "workshop/" else " Everything here is free, with no ads."
    return (f'<aside class="coffee"><p><b>{head}</b>{free} {text}</p>'
            f'<a class="cfbtn" href="{esc(url)}" target="_blank" rel="noopener">☕ Buy me a coffee</a></aside>')


def coffee_html(lang, slug):
    """Coffee box: English project stories and Workshop only (not Contact, The Boat or other pages)."""
    if lang != "en":
        return ""
    if slug.rstrip("/") in order:
        return coffee_box("story")
    return coffee_box(slug) if slug in COFFEE_LEAD else ""


def end_boxes(lang, slug, rel, path):
    """Coffee and feedback boxes; side by side on wide screens when both are there."""
    c, f = coffee_html(lang, slug), feedback_html(lang, slug, rel, path)
    return f'<div class="ends">{c}{f}</div>' if c and f else c + f

def analytics_html(lang):
    """Google Analytics (site.yml ga_id), loaded only after the visitor accepts cookies (GDPR).
    The choice is kept in localStorage; the footer link 'Cookie settings' asks again."""
    gid = site.get("ga_id", "")
    if not gid:
        return ""
    u = UI[lang]
    return (f'<div class="ck" id="ck" hidden role="dialog" aria-live="polite"><p>{u["ck_text"]}</p>'
            f'<button type="button" id="ckyes">{u["ck_yes"]}</button><button type="button" id="ckno" class="ghost">{u["ck_no"]}</button></div>'
            "<script>(function(){var id=" + json.dumps(gid) + ",k='sv-cookies',b=document.getElementById('ck');"
            "function get(){try{return localStorage.getItem(k)}catch(e){return null}}"
            "function set(v){try{localStorage.setItem(k,v)}catch(e){}}"
            "function ga(){if(window.svGA)return;window.svGA=1;var s=document.createElement('script');s.async=1;"
            "s.src='https://www.googletagmanager.com/gtag/js?id='+id;document.head.appendChild(s);"
            "window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};gtag('js',new Date());gtag('config',id)}"
            "var c=get();if(c==='yes')ga();else if(c!=='no')b.hidden=false;"
            "document.getElementById('ckyes').onclick=function(){set('yes');b.hidden=true;ga()};"
            "document.getElementById('ckno').onclick=function(){set('no');b.hidden=true};"
            "var l=document.getElementById('cklink');if(l)l.onclick=function(e){e.preventDefault();"
            "try{localStorage.removeItem(k)}catch(x){}location.reload()}})();</script>")

def ld_html(items):
    """Structured data (schema.org JSON-LD) for search engines; invisible to visitors."""
    if not items:
        return ""
    data = items[0] if len(items) == 1 else {"@context": "https://schema.org", "@graph": items}
    if len(items) == 1:
        data = {"@context": "https://schema.org", **data}
    return '\n<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def ld_owner():
    return {"@type": "Person", "name": "Viktor", "url": f"{BASE}/about/"}


def ld_crumbs(lang, items):
    """items: [(name, slug)], slug relative to the language root."""
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": f"{BASE}/{url_of(lang)}{sl}"}
        for i, (n, sl) in enumerate(items)]}


def with_name(t):
    """'<t> · Sailing Vira', or just <t> when that would pass 70 characters (Bing and Google cut longer titles)."""
    full = f"{t} · {site['name']}"
    return full if len(full) <= 70 else t


def search_title(m, title):
    """'search_title' in front matter: the headline in Google and the browser tab; the page keeps its title."""
    return with_name(m.get('search_title') or title)


RELATED = {"en": "Related stories", "ua": "Схожі історії"}

SEARCH_UI = {
    "en": {"title": "Search", "lead": "Search all the stories, chapters and pages.", "ph": "e.g. Dyneema, ELCI, PyPilot, epoxy…",
           "none": "Nothing found. Try another word.", "found": "found", "short": "Type at least 2 letters."},
    "ua": {"title": "Пошук", "lead": "Пошук по всіх історіях, розділах і сторінках.", "ph": "напр. Dyneema, ELCI, PyPilot, епоксидка…",
           "none": "Нічого не знайдено. Спробуйте інше слово.", "found": "знайдено", "short": "Введіть щонайменше 2 літери."},
}


def plain(blocks):
    """Text of a list of blocks, without tags (for the search index)."""
    out = []
    for b in blocks:
        if "p" in b:
            out.append(b["p"])
        elif "h3" in b:
            out.append(b["h3"])
        elif "ul" in b:
            out += b["ul"]
        elif "items" in b:
            out += [" ".join(str(x or "") for x in it[2:5]) for it in b["items"]]
        elif "table" in b:
            out += [" ".join(r) for r in b["table"]]
        elif "video" in b:
            out.append(b["video"][0])
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", " ".join(out)))).strip()


SEARCH = {l: [] for l in LANGS}  # per language: {p: page title, c: chapter, u: address, t: text}


def page(slug, lang, title, desc, body, image="", lightbox=False, tab=None, home=False, path=None, ld=None, noindex=False):
    path = path or url_of(lang) + slug + "index.html"
    rel = "../" * path.count("/")
    home_href = rel + url_of(lang) or "./"
    alts = "".join(f'<link rel="alternate" hreflang="{HTML_LANG[l]}" href="{BASE}/{url_of(l)}{slug}">' for l in LANGS)
    alts += f'<link rel="alternate" hreflang="x-default" href="{BASE}/{slug}">'
    robots = '<meta name="robots" content="noindex, nofollow">' if site.get("noindex") else ""
    if noindex == "hidden" and not robots:  # direct-link pages (e.g. /p/ for the QR code): no search engines at all
        robots = '<meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex">'
    elif noindex and not robots:
        robots = '<meta name="robots" content="noindex">'
    lang_links = "".join(
        f'<a href="{rel + url_of(l) + slug or "./"}" hreflang="{HTML_LANG[l]}"{" aria-current=page" if l == lang else ""}>{ {"en": "EN", "ua": "УКР"}[l]}</a>'
        for l in LANGS)
    tabs = "".join(
        f'<a href="{esc(tab_href(k, lang, rel))}"{" aria-current=page" if k == tab else ""}'
        f'{" target=_blank rel=noopener" if TAB[k][0] is None else ""}>{lab[lang]}</a>' for k, _, lab in TABS)
    img_abs = image if re.match(r"https?://", image or "") else BASE + "/" + (image or "").lstrip("/")
    og_img = f'<meta property="og:image" content="{esc(size(img_abs, "w1200"))}">' if image else ""
    lb = ""
    if lightbox:
        lb = (f'<div class="lb" id="lb" hidden><img id="lbimg" alt="{UI[lang]["open"]}"><div class="bar"><span id="lbcap"></span>'
              f'<span class="ctl"><button id="lbprev" aria-label="{UI[lang]["prev"]}">←</button>'
              f'<button id="lbnext" aria-label="{UI[lang]["next"]}">→</button>'
              f'<button id="lbclose">{UI[lang]["close"]}</button></span></div></div>'
              f'<script src="{rel}assets/app.js?v={ASSET_V}"></script>')
    banner = asset(site.get("banner_home" if home else "banner_strip"), rel)
    hero = f'<img class="hero-logo" src="{rel}assets/logo-round.webp" width="120" height="120" alt="{esc(site['name'])}">' + (f'<div class="hero-t"><h1>{esc(text(site["home"]["title"], lang))}</h1></div>' if home else "")
    doc = f"""<!doctype html>
<html lang="{HTML_LANG[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}<link rel="canonical" href="{BASE}/{url_of(lang)}{slug}">{alts}
<meta property="og:type" content="article"><meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{BASE}/{url_of(lang)}{slug}">{og_img}{ld_html(ld)}
<link rel="preload" as="image" href="{esc(banner)}" fetchpriority="high"><link rel="icon" href="/favicon.ico" sizes="any"><link rel="icon" type="image/png" href="/assets/favicon-32.png"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png"><link rel="preconnect" href="https://blogger.googleusercontent.com"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{rel}assets/style.css?v={ASSET_V}">
</head>
<body>
<header class="banner{" home" if home else ""}" style="background-image:url('{esc(banner)}')">
<div class="band"><a class="brand" href="{home_href}">{esc(site["name"])}</a>
<a class="srch" href="{rel}{url_of(lang)}search/" aria-label="{SEARCH_UI[lang]["title"]}" title="{SEARCH_UI[lang]["title"]}"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2.2"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg></a><span class="lang">{lang_links}</span>
<nav class="tabs" aria-label="{"Sections" if lang == "en" else "Розділи"}">{tabs}</nav></div>
{hero}</header>
<div class="wrap">
{body}
{end_boxes(lang, slug, rel, path)}
<footer class="foot mono"><a href="{esc(site.get("diary_url") or site["blog_url"])}" target="_blank" rel="noopener">{UI[lang]["blog"]} ↗</a>
<a href="{esc(site.get("youtube_url", ""))}" target="_blank" rel="noopener">YouTube ↗</a>
<span>© {esc(site["name"])}</span>
<span>{UI[lang]["risk"]} <a href="{(BASE + "/" if path == "404.html" else rel) + url_of(lang)}disclaimer/">{UI[lang]["disc"]}</a></span>{(' <a href="#" id="cklink">' + UI[lang]["ck_set"] + "</a>") if site.get("ga_id") else ""}</footer>
</div>
{lb}
{analytics_html(lang)}
</body>
</html>
"""
    os.makedirs(os.path.dirname(f"{OUT}/{path}") or OUT, exist_ok=True)
    open(f"{OUT}/{path}", "w", encoding="utf-8").write(doc)


def cards_html(ids, lang, rel):
    ui, cards = UI[lang], []
    for pid in ids:
        p, _ = project(pid, lang)
        m = p["meta"]
        photos = photos_of(p)
        dates = sorted(d for c in p["chapters"] for d in chapter_info(c)[0] if d)
        when = month_span(dates[0], dates[-1], lang) + " · " if dates else ""
        cover = m.get("cover") or (photos[-1] if photos else "")
        cards.append(f'<a class="card" href="{rel}{pid}/"><div class="ph" style="background-image:url(\'{esc(size(cover, "w600"))}\')"></div>'
                     f'<div class="tx"><h3>{esc(m["title"])}</h3><p>{esc(m.get("description", ""))}</p>'
                     f'<span class="mono">{when}{len(photos)} {ui["photos"]}</span></div></a>')
    return f'<div class="cards">{"".join(cards)}</div>'


def groups_html(tab, lang, rel):
    out = []
    for s in sections:
        if s.get("tab", "projects") != tab:
            continue
        ids = [pid for pid in order if EN[pid]["meta"].get("section") == s["id"]]
        if ids:
            out.append(f'<section class="group"><h2>{esc(text(s["title"], lang))} <span class="mono">{len(ids)} {UI[lang]["projects"]}</span></h2>'
                       + cards_html(ids, lang, rel) + "</section>")
    return "\n".join(out)


def tab_of(pid):
    s = next((x for x in sections if x["id"] == EN[pid]["meta"].get("section")), {})
    return s.get("tab", "projects")


def latest_posts(n=5):
    """Newest diary posts from the saved blog data (the Home page refreshes them live from Blogger)."""
    seen, out = set(), []
    for v in sorted(sec.values(), key=lambda v: v["date"], reverse=True):
        if v["kind"] != "post" or v["url"] in seen:
            continue
        seen.add(v["url"])
        img = next((PHOTOS[i] for x in sec.values() if x["url"] == v["url"] for i in x["imgs"] if i in PHOTOS), "")
        out.append((v["date"], v["ptitle"].strip(), v["url"], img))
        if len(out) == n:
            break
    return out


PAGES = {  # simple pages, filled in step by step
    "boat": {"en": ("The Boat", "The Irwin Citation 34: what she is, what I like and dislike about her, and every upgrade I made."),
             "ua": ("Човен", "Irwin Citation 34: що це за човен, що мені в ньому подобається і ні, і всі мої покращення.")},
    "workshop": {"en": ("Workshop", "3D models, drawings and electronics from the rebuild, free to download."),
                 "ua": ("Майстерня", "3D-моделі, креслення й електроніка з відновлення, можна завантажити безкоштовно.")},
    "videos": {"en": ("Videos", "Sailing and project videos from the Sailing Vira channel."),
               "ua": ("Відео", "Відео з плавань і проєктів на каналі Sailing Vira.")},
    "about": {"en": ("About me", "Who is behind Vira."), "ua": ("Про мене", "Хто стоїть за «Вірою».")},
    "contact": {"en": ("Contact", "Questions about the boat or the projects? Write to me."),
                "ua": ("Контакти", "Питання про човен чи проєкти? Пишіть.")},
}
SOON = {"en": "This page is being built. Come back soon.", "ua": "Ця сторінка ще будується. Зазирніть трохи згодом."}
HOME_UI = {
    "en": {"projects_t": "Projects", "projects_p": "Everything I rebuilt on Vira, one story per project.",
           "all": "All {n} projects →", "sail_p": "Days on the water: from Lake Travis to Galveston Bay.",
           "diary_t": "Latest from the diary", "diary_all": "Open the diary →", "go": "Open →",
           "new_t": "New on the site"},
    "ua": {"projects_t": "Проєкти", "projects_p": "Усе, що я відновив на «Вірі», по історії на кожен проєкт.",
           "all": "Усі {n} проєкти →", "sail_p": "Дні на воді: від озера Тревіс до Галвестонської затоки.",
           "diary_t": "Свіже зі щоденника", "diary_all": "Відкрити щоденник →", "go": "Відкрити →",
           "new_t": "Нове на сайті"},
}


# ---------------------------------------------------------------- build
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(f"{OUT}/assets")
shutil.copytree(f"{B}/tools/assets", f"{OUT}/assets", dirs_exist_ok=True)  # incl. assets/photos/
shutil.copy(f"{B}/tools/assets/favicon.ico", f"{OUT}/favicon.ico")  # browsers ask for /favicon.ico
# Sailing log: published at /sailing-log/ but not linked from any page and not in the sitemap (Viktor, Nov 2026)
os.makedirs(f"{OUT}/sailing-log", exist_ok=True)
log_html = open(f"{B}/sailing-log/index.html", encoding="utf-8").read()
if site.get("coffee_url") and '<footer class="foot' in log_html:  # coffee box above the log's footer, own small style
    log_html = log_html.replace('<footer class="foot', (
        '<style>.coffee{margin:40px 0 0;padding:18px 20px;border:1px solid var(--brass);border-left:6px solid var(--brass);'
        'border-radius:6px;background:var(--paper);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 20px}'
        '.coffee p{margin:0;font-size:18px;flex:1 1 260px}.cfbtn{font-family:var(--f-display);font-size:20px;font-weight:600;'
        'text-transform:uppercase;letter-spacing:.04em;padding:8px 22px;border-radius:6px;background:var(--brass);color:#fff;'
        'text-decoration:none;white-space:nowrap}</style>' + coffee_box("log") + '\n  <footer class="foot'), 1)
log_html = log_html.replace('<img id="lb-img" alt="">', '<img id="lb-img" alt="Photo">')  # no empty alt (Bing warning)
open(f"{OUT}/sailing-log/index.html", "w", encoding="utf-8").write(log_html)

posts = {(v["date"], v["ptitle"]) for v in sec.values() if v["kind"] == "post"}
stats = {"posts": len(posts), "photos": sum(len(photos_of(EN[p])) for p in order),
         "first": min(p[0] for p in posts)[:4], "last": max(p[0] for p in posts)[:4],
         "days": max(d for p in posts for d in (daynums(p[1]) or [0]))}
def photo_key(u):
    """A Blogger photo URL without its size part, to compare photos across sizes."""
    return re.sub(r"/[swh]\d+[^/]*/([^/]+)$", r"/\1", re.sub(r"=[swh]\d+[^/]*$", "", u or ""))


def latest_chapters(lang, n=3):
    """The n newest story chapters (by their newest diary link); ties keep the order of the diary post."""
    sec_pos = {}  # (diary url, project) -> position of that section in the blog data
    for k, v in sec.items():
        sec_pos.setdefault((v["url"], v["sub"]), int(k[1:]))
    out = []
    for pid in order:
        p, _ = project(pid, lang)
        for ci, c in enumerate(p["chapters"]):
            dated = sorted((POSTS[u][0], u) for u in c["links"] if u in POSTS)
            if not dated:
                continue
            d, u = dated[-1]
            keys = {photo_key(PHOTOS[i]) for x in sec.values() if x["url"] == u for i in x["imgs"] if i in PHOTOS}
            ph = [x for b in c["blocks"] if "g" in b for x, _ in b["g"]]
            img = next((x for x in ph if photo_key(x) in keys), ph[-1] if ph else p["meta"].get("cover", ""))
            out.append((d, -sec_pos.get((u, pid), 10**6), pid, ci + 1, c["h"], p["meta"]["title"], img))
    out.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return out[:n]


LATEST = latest_posts()

for lang in LANGS:
    ui = UI[lang]
    # -- project pages
    for i, pid in enumerate(order):
        p, translated = project(pid, lang)
        m = p["meta"]
        s = next(x for x in sections if x["id"] == m.get("section"))
        group = text(s["title"], lang)
        title, blurb = m.get("title", pid), m.get("description", "")
        toc, body = [], []
        if p["intro"]:
            body.append('<div class="intro">' + blocks_html(p["intro"], lang, title) + "</div>")
        for ci, c in enumerate(p["chapters"]):
            (a, b), days = chapter_info(c)
            log = (f'<span>{ui["day"]} {days[0] if days[0] == days[-1] else f"{days[0]}–{days[-1]}"}</span>' if days
                   else f'<span>{ui["story_page"]}</span>') + (f"<span>{span(a, b, lang)}</span>" if a else "")
            toc.append(f'<a href="#c{ci + 1}">{esc(c["h"])}</a>')
            body.append(f'<section class="chap" id="c{ci + 1}"><h2>{esc(c["h"])}</h2><div class="log mono">{log}</div>\n'
                        + blocks_html(c["blocks"], lang, f"{title}: {c['h']}") + "</section>")
        prev, nxt = (order[i - 1] if i else None), (order[i + 1] if i + 1 < len(order) else None)
        nav = '<nav class="pnav">' + (
            f'<a href="../{prev}/"><span class="mono">← {ui["prev"]}</span><b>{esc(project(prev, lang)[0]["meta"]["title"])}</b></a>'
            if prev else "<span></span>") + (
            f'<a href="../{nxt}/"><span class="mono">{ui["next"]} →</span><b>{esc(project(nxt, lang)[0]["meta"]["title"])}</b></a>'
            if nxt else "") + "</nav>"
        note = "" if translated else f'<p class="note">{ui["missing"]}</p>'
        head = (f'<header class="phead"><span class="eyebrow">{esc(group)}</span><h1>{esc(title)}</h1>'
                f'<p>{esc(blurb)}</p>{note}</header>')
        rel_ids = [r for r in (EN[pid]["meta"].get("related") or []) if r in EN and r != pid][:2]
        related = (f'<section class="related"><h2>{RELATED[lang]}</h2>{cards_html(rel_ids, lang, "../")}</section>' if rel_ids else "")
        html_body = (head + f'<div class="layout"><div class="story">' + "\n".join(body) + "</div>"
                     f'<aside class="toc">{"".join(toc)}</aside></div>' + related + nav)
        photos = photos_of(p)
        base_u = f"{url_of(lang)}{pid}/"
        if p["intro"]:
            SEARCH[lang].append({"p": title, "c": "", "u": base_u, "t": plain(p["intro"])})
        for ci, c in enumerate(p["chapters"]):
            SEARCH[lang].append({"p": title, "c": c["h"], "u": f"{base_u}#c{ci + 1}", "t": plain(c["blocks"])})
        cover = m.get("cover") or (photos[-1] if photos else "")
        dates = sorted(d for c in p["chapters"] for d in chapter_info(c)[0] if d)
        art = {"@type": "Article", "headline": m.get("search_title") or title, "name": title, "description": blurb,
               "inLanguage": HTML_LANG[lang], "author": ld_owner(), "publisher": {"@type": "Organization", "name": site["name"], "url": BASE},
               "mainEntityOfPage": f"{BASE}/{url_of(lang)}{pid}/", "isPartOf": {"@type": "WebSite", "name": site["name"], "url": BASE}}
        if cover:
            art["image"] = size(cover if re.match(r"https?://", cover) else BASE + "/" + cover.lstrip("/"), "w1200")
        if dates:
            art["datePublished"], art["dateModified"] = dates[0], dates[-1]
        tab_slug = "voyages/" if tab_of(pid) == "sailing" else "projects/"
        crumbs = ld_crumbs(lang, [(site["name"], ""), (TAB[tab_of(pid)][1][lang], tab_slug), (title, f"{pid}/")])
        page(f"{pid}/", lang, search_title(m, title), blurb, html_body,
             cover, lightbox=True, tab=tab_of(pid), ld=[art, crumbs])

    # -- projects and sailing lists
    for key, slug in (("projects", "projects/"), ("sailing", "voyages/")):
        label = TAB[key][1][lang]
        lead = HOME_UI[lang]["projects_p"] if key == "projects" else HOME_UI[lang]["sail_p"]
        st = text((site.get("search_titles") or {}).get(key), lang) if (site.get("search_titles") or {}).get(key) else ""
        page(slug, lang, with_name(st or label), lead,
             f'<header class="phead"><h1>{esc(label)}</h1><p>{esc(lead)}</p></header>' + groups_html(key, lang, "../"),
             tab=key, ld=[ld_crumbs(lang, [(site["name"], ""), (label, slug)])])

    # -- site pages from content/<lang>/pages (fall back to English)
    for gid, enp in PG["en"].items():
        pg = PG[lang].get(gid) or enp
        m = {**enp["meta"], **{k: v for k, v in pg["meta"].items() if v}}
        slug, rel = m["slug"], "../" * (url_of(lang) + m["slug"]).count("/")
        title, blurb = m.get("title", gid), m.get("description", "")
        body, toc = [], []
        if pg["intro"]:
            body.append('<div class="intro">' + blocks_html(pg["intro"], lang, title, rel) + "</div>")
        for ci, c in enumerate(pg["chapters"]):
            (a, b2), days = chapter_info(c)
            log = f'<div class="log mono"><span>{span(a, b2, lang)}</span></div>' if a else ""
            toc.append(f'<a href="#c{ci + 1}">{esc(c["h"])}</a>')
            body.append(f'<section class="chap" id="c{ci + 1}"><h2>{esc(c["h"])}</h2>{log}\n'
                        + blocks_html(c["blocks"], lang, f"{title}: {c['h']}", rel) + "</section>")
        note = "" if gid in PG[lang] or lang == "en" else f'<p class="note">{ui["missing"]}</p>'
        eyebrow = f'<span class="eyebrow">{esc(m["eyebrow"])}</span>' if m.get("eyebrow") else ""
        head = f'<header class="phead">{eyebrow}<h1>{esc(title)}</h1><p>{esc(blurb)}</p>{note}</header>'
        if m.get("portrait"):  # e.g. About me: a photo next to the title (assets/... or a full URL)
            src = m["portrait"] if m["portrait"].startswith("http") else rel + m["portrait"]
            head = (f'<div class="phead-p">{head}<img class="portrait" src="{esc(src)}" '
                    f'alt="{esc(m.get("eyebrow") or title)}" width="500" height="620"></div>')
        if m.get("updated"):  # e.g. the Upgrades log, kept in step with the blog page
            body.append(f'<p class="updated mono">{UPDATED[lang]}: {fmt_full(str(m["updated"]), lang)}</p>')
        side = f'<aside class="toc">{"".join(toc)}</aside>' if len(toc) > 2 else ""
        if slug != "contact/" and not m.get("hidden"):
            SEARCH[lang].append({"p": title, "c": "", "u": f"{url_of(lang)}{slug}", "t": plain(pg["intro"])})
            for ci, c in enumerate(pg["chapters"]):
                SEARCH[lang].append({"p": title, "c": c["h"], "u": f"{url_of(lang)}{slug}#c{ci + 1}", "t": plain(c["blocks"])})
        page(slug, lang, search_title(m, title), blurb,
             head + f'<div class="layout{"" if side else " one"}"><div class="story">' + "\n".join(body) + f"</div>{side}</div>",
             m.get("cover", ""), lightbox=True, tab=m.get("tab"), noindex="hidden" if m.get("hidden") else False)

    # -- simple pages (being built) for tabs without a content page
    have = {PG["en"][g]["meta"].get("slug") for g in PG["en"]}
    for key, t in PAGES.items():
        if TAB[key][0] in have:
            continue
        label, lead = t[lang]
        extra = ""
        if key == "videos":
            extra = f'<p><a href="{esc(site.get("youtube_url", ""))}" target="_blank" rel="noopener">YouTube: @sailingvira ↗</a></p>'
        page(TAB[key][0], lang, f"{label} · {site['name']}", lead,
             f'<header class="phead"><h1>{esc(label)}</h1><p>{esc(lead)}</p></header>'
             f'<p class="pending">{SOON[lang]}</p>{extra}', tab=key)

    # -- home
    h, hu = site["home"], HOME_UI[lang]
    MOSAIC = [pid for pid in order if tab_of(pid) == "projects"]
    MOSAIC = MOSAIC[:len(MOSAIC) // 8 * 8] or MOSAIC  # full rows of 8 only
    mosaic = "".join(
        f'<i title="{esc(project(pid, lang)[0]["meta"]["title"])}" '
        f'style="background-image:url(\'{esc(size(EN[pid]["meta"].get("cover", ""), "s200-c"))}\')"></i>'
        for pid in MOSAIC)
    proj_n = sum(1 for pid in order if tab_of(pid) == "projects")
    rows = "".join(
        f'<a class="drow" href="{esc(u)}" target="_blank" rel="noopener"><i style="background-image:url(\'{esc(size(img, "w240"))}\')"></i>'
        f'<span><b>{esc(t)}</b><span class="mono">{fmt(d, lang)}</span></span></a>' for d, t, u, img in LATEST)
    news = "".join(
        f'<a class="drow" href="{pid}/#c{cn}"><i style="background-image:url(\'{esc(size(img, "w240"))}\')"></i>'
        f'<span><b>{esc(ch)}</b><span class="mono">{esc(st)} · {fmt(d, lang)}</span></span></a>'
        for d, _, pid, cn, ch, st, img in latest_chapters(lang, 4))
    sail_cover = EN["galveston-bay-sailing"]["meta"].get("cover", "")
    boat_cover = site.get("tile_boat") or EN["hull-bottom"]["meta"].get("cover", "")
    root = "../" if lang == "ua" else ""  # home page -> site root, for assets/

    def simple(key):  # a tile; a photo on top if content/site.yml has tile_<key>
        img = site.get(f"tile_{key}")
        ph = (f'<div class="ph" style="background-image:url(\'{esc(asset(img, root))}\')"></div>' if img else "")
        return (f'<a class="tile" href="{TAB[key][0]}">{ph}<h2>{PAGES[key][lang][0]}</h2>'
                f'<p>{esc(PAGES[key][lang][1])}</p><span class="go">{hu["go"]}</span></a>')
    video_tile = simple("videos")
    if VIDEOS:
        v = VIDEOS[0]
        video_tile = (f'<a class="tile" href="videos/"><div class="ph" style="background-image:url(\'https://i.ytimg.com/vi/{esc(v["id"])}/hqdefault.jpg\')"></div>'
                      f'<h2>{PAGES["videos"][lang][0]}</h2><p>{esc(v["title"])}</p><span class="go">{hu["go"]}</span></a>')
    diary_feed = (site.get("diary_url") or site["blog_url"]).rstrip("/")
    months = json.dumps(UI[lang]["months"], ensure_ascii=False)
    body = f"""<header class="mast"><span class="eyebrow">{esc(text(h["eyebrow"], lang))}</span>
<p>{esc(text(h["intro"], lang))}</p>
<div class="stats mono"><span><b>{stats["posts"]}</b>{ui["posts"]}</span><span><b>{stats["days"]}</b>{ui["days"]}</span>
<span><b>{f'{stats["photos"]:,}'.replace(",", " " if lang == "ua" else ",")}</b>{ui["photos"]}</span>
<span><b>{stats["first"]}–{stats["last"]}</b>{ui["years"]}</span></div></header>
<div class="tiles">
<div class="tile wide"><h2><a href="projects/">{hu["projects_t"]}</a></h2><p>{hu["projects_p"]}</p>
<a class="mosaic" href="projects/" aria-label="{esc(hu["all"].format(n=proj_n))}">{mosaic}</a><a class="go" href="projects/">{hu["all"].format(n=proj_n)}</a></div>
<a class="tile" href="boat/"><div class="ph" style="background-image:url('{esc(asset(size(boat_cover, "w600"), root))}')"></div>
<h2>{PAGES["boat"][lang][0]}</h2><p>{esc(PAGES["boat"][lang][1])}</p><span class="go">{hu["go"]}</span></a>
<a class="tile" href="voyages/"><div class="ph" style="background-image:url('{esc(size(sail_cover, "w600"))}')"></div>
<h2>{TAB["sailing"][1][lang]}</h2><p>{hu["sail_p"]}</p><span class="go">{hu["go"]}</span></a>
<div class="tile wide"><h2>{hu["new_t"]}</h2><div class="diary">{news}</div></div>
<div class="tile wide"><h2><a href="{esc(diary_feed)}" target="_blank" rel="noopener">{hu["diary_t"]}</a></h2>
<div class="diary" id="diary">{rows}</div><a class="go" href="{esc(diary_feed)}" target="_blank" rel="noopener">{hu["diary_all"]}</a></div>
{simple("workshop")}{video_tile}{simple("about")}{simple("contact")}
</div>
<script>
window.svDiary = function (d) {{
  var e = (d.feed && d.feed.entry) || [], m = {months}, box = document.getElementById("diary"), h = "";
  e.forEach(function (x) {{
    var l = (x.link || []).filter(function (k) {{ return k.rel === "alternate"; }})[0];
    if (!l) return;
    var t = (x.title.$t || "").replace(/[<&]/g, function (c) {{ return c === "<" ? "&lt;" : "&amp;"; }});
    var p = x.published.$t, dt = (+p.slice(8, 10)) + " " + m[+p.slice(5, 7) - 1] + " " + p.slice(0, 4);
    var img = x.media$thumbnail ? x.media$thumbnail.url.replace(/s72-c/, "w240-h180-c") : "";
    h += '<a class="drow" href="' + l.href + '" target="_blank" rel="noopener"><i style="background-image:url(\\'' + img + '\\')"></i><span><b>' + t + '</b><span class="mono">' + dt + '</span></span></a>';
  }});
  if (h) box.innerHTML = h;
}};
</script>
<script src="{esc(diary_feed)}/feeds/posts/default?alt=json-in-script&amp;max-results=5&amp;callback=svDiary" async></script>"""
    hst = (site.get("search_titles") or {}).get("home")
    home_title = with_name(text(hst, lang)) if hst else f"{site['name']} · {text(h['eyebrow'], lang)}"
    org = {"@type": "Organization", "@id": f"{BASE}/#org", "name": site["name"], "url": BASE,
           "logo": f"{BASE}/assets/logo-round.png", "founder": ld_owner(),
           "sameAs": [u for u in (site.get("youtube_url"), site.get("diary_url")) if u]}
    web = {"@type": "WebSite", "name": site["name"], "url": BASE, "inLanguage": [HTML_LANG[l] for l in LANGS], "publisher": {"@id": f"{BASE}/#org"}}
    page("", lang, home_title, text(h["intro"], lang), body,
         site.get("banner_home", ""), tab="home", home=True, ld=[org, web])

# -- search pages: index + a page that searches it in the browser
for lang in LANGS:
    su = SEARCH_UI[lang]
    os.makedirs(f"{OUT}/{url_of(lang)}search", exist_ok=True)
    json.dump([e for e in SEARCH[lang] if e["t"] or e["c"]], open(f"{OUT}/{url_of(lang)}search/index.json", "w"), ensure_ascii=False, separators=(",", ":"))
    root = "../" * (url_of(lang) + "search/").count("/")
    body = (f'<header class="phead"><h1>{su["title"]}</h1><p>{su["lead"]}</p></header>'
            f'<form class="sbox" role="search" onsubmit="return false"><input id="q" type="search" autocomplete="off" '
            f'placeholder="{esc(su["ph"])}" aria-label="{su["title"]}"></form><p class="mono" id="sinfo"></p><div id="sres"></div>'
            "<script>(function(){var T=" + json.dumps({k: su[k] for k in ("none", "found", "short")}, ensure_ascii=False) + ",R=" + json.dumps(root) + ",D=null;"
            "function n(s){return(s||'').toLowerCase().normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').replace(/[\u2019\u02bc]/g,\"'\")}"
            "function e(s){return s.replace(/[&<>\"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]})}"
            "var q=document.getElementById('q'),out=document.getElementById('sres'),info=document.getElementById('sinfo');"
            "function run(){var v=q.value.trim();try{history.replaceState(null,'',v?'?q='+encodeURIComponent(v):location.pathname)}catch(x){}"
            "var w=n(v).split(/\\s+/).filter(function(x){return x.length>1});if(!w.length){out.innerHTML='';info.textContent=v?T.short:'';return}"
            "if(!D){fetch('index.json').then(function(r){return r.json()}).then(function(d){D=d.map(function(x){return{x:x,a:n(x.p),b:n(x.c),c:n(x.t)}});run()});return}"
            "var res=[];D.forEach(function(d){var s=0;for(var i=0;i<w.length;i++){var k=w[i],h=(d.a.indexOf(k)>=0?8:0)+(d.b.indexOf(k)>=0?5:0),m=d.c.split(k).length-1;if(!h&&!m)return;s+=h+Math.min(m,6)}res.push([s,d])});"
            "res.sort(function(a,b){return b[0]-a[0]});info.textContent=res.length+' '+T.found;if(!res.length){out.innerHTML='<p>'+T.none+'</p>';return}"
            "out.innerHTML=res.slice(0,40).map(function(r){var d=r[1],t=d.x.t,i=d.c.indexOf(w[0]),a=Math.max(0,i-90),sn=(a?'…':'')+t.slice(a,a+230)+(t.length>a+230?'…':'');"
            "sn=e(sn);w.forEach(function(k){var re=new RegExp('('+k.replace(/[.*+?^${}()|[\\]\\\\]/g,'\\\\$&')+')','gi');sn=sn.replace(re,'<mark>$1</mark>')});"
            "return '<a class=\"sr\" href=\"'+R+d.x.u+'\"><b>'+e(d.x.p)+(d.x.c?' <span>· '+e(d.x.c)+'</span>':'')+'</b><span class=\"sn\">'+sn+'</span></a>'}).join('')}"
            "var tm;q.addEventListener('input',function(){clearTimeout(tm);tm=setTimeout(run,150)});"
            "var p=new URLSearchParams(location.search).get('q');if(p){q.value=p;run()}q.focus()})();</script>")
    page("search/", lang, f"{su['title']} · {site['name']}", su["lead"], body, noindex=True)

# -- 404, sitemap, robots
page("", "en", f"{UI['en']['notfound']} · {site['name']}", UI["en"]["notfound_text"],
     f'<header class="phead"><h1>{UI["en"]["notfound"]}</h1><p><a href="{BASE}/projects/">{UI["en"]["notfound_text"]}</a></p></header>',
     path="404.html")
slugs = [""] + [s for k, s, _ in TABS if s] + [f"{pid}/" for pid in order] + [g["meta"]["slug"] for g in PG["en"].values() if not g["meta"].get("hidden")]
urls = [url_of(l) + s for l in LANGS for s in dict.fromkeys(slugs)]
open(f"{OUT}/sitemap.xml", "w").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"  <url><loc>{BASE}/{u}</loc></url>\n" for u in urls) + "</urlset>\n")
open(f"{OUT}/robots.txt", "w").write(
    "User-agent: *\nDisallow: /\n" if site.get("noindex") else f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
open(f"{OUT}/.nojekyll", "w").write("")
for old_slug, new_slug in (site.get("redirects") or {}).items():  # moved pages: tiny pages that forward
    for l in LANGS:
        target = f"{BASE}/{url_of(l)}{new_slug}"
        os.makedirs(f"{OUT}/{url_of(l)}{old_slug}", exist_ok=True)
        open(f"{OUT}/{url_of(l)}{old_slug}index.html", "w").write(
            f'<!doctype html><meta charset="utf-8"><title>Moved · {site["name"]}</title><meta name="robots" content="noindex">'
            f'<meta name="description" content="This page has moved to {target}">'
            f'<link rel="canonical" href="{target}"><meta http-equiv="refresh" content="0; url={target}">'
            f'<h1>This page has moved</h1><p><a href="{target}">{target}</a></p>')
if site.get("coffee_url"):  # sailingvira.com/coffee/ -> Buy Me a Coffee page
    t = site["coffee_url"]
    os.makedirs(f"{OUT}/coffee", exist_ok=True)
    open(f"{OUT}/coffee/index.html", "w").write(
        f'<!doctype html><meta charset="utf-8"><title>Buy me a coffee · {site["name"]}</title><meta name="robots" content="noindex">'
        f'<meta name="description" content="Support Sailing Vira on Buy Me a Coffee.">'
        f'<meta http-equiv="refresh" content="0; url={t}"><h1>Buy me a coffee</h1><p><a href="{t}">{t}</a></p>')
if VIDEOS:  # saved with the site, so a later build can reuse it when YouTube is down
    open(f"{OUT}/videos.json", "w").write(json.dumps(VIDEOS, ensure_ascii=False))
os.system(f'{sys.executable} "{B}/tools/blogger_theme.py" "{B}" "{OUT}/blogger-theme.xml"')
print(f"site/: {len(order)} projects x {len(LANGS)} languages, {stats['photos']} photos, "
      f"Ukrainian translated: {sum(1 for p in order if p in P['ua'])}, noindex: {bool(site.get('noindex'))}")

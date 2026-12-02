# CLAUDE.md: sailingvira

Project site for **Vira**, a 1978 Irwin Citation 34 being rebuilt by Viktor. The site turns the
day-by-day Blogger diary (https://irwin34.blogspot.com) into project stories.
The site is live at **sailingvira.com** (GitHub Pages custom domain since 14 Nov 2026; DNS at imena.ua, MX/TXT for email untouched). Old partyvi.github.io/sailingvira links redirect there.

## Agreed decisions (keep to these; ask before changing them)

- **Audience:** public. Irwin owners, DIY boaters, sailors, search engines. Every project gets its own page and URL.
- **Languages:** English and Ukrainian from the start (`/engine/` and `/ua/engine/`; folders and keys use `ua`, the HTML language code stays `uk`). Every update is written in both.
- **Structure:** 2 levels. 8 sections (`content/sections.yml`), 36 projects (`content/en/projects/`). Moved pages forward via `redirects:` in `content/site.yml`.
- **Tabs (agreed Nov 2026, style A 'Logbook'):** Home · The Boat · Projects · Sailing · Boat diary (Blogger at
  diary.sailingvira.com; story Diary links keep the irwin34.blogspot.com URLs, Blogger redirects them) · Workshop · Videos · Links (Useful links page,
  `content/*/pages/links.md`, Nov 2026) · About me · Contact. A section with `tab: sailing` shows under Sailing
  (`/voyages/`), the rest under Projects (`/projects/`). Project URLs stay `/<id>/`.
- **Tone:** first person, Viktor's voice, "telling the story by a campfire". Simple, human, short sentences,
  his small jokes and reactions. Keep ALL facts, numbers, part names and prices. No generic explanations,
  no teacher tone.
- **Lists and reference pages** (Upgrades log, likes/dislikes and similar): copy Viktor's own items from the blog
  item by item, with their years. Never shorten, merge or summarize them; fix only typos.
- **Languages stay in sync** (Viktor, Nov 2026): when Viktor edits one language in Pages CMS (commits "via Pages CMS"),
  mirror the same change in the other language. Check for such commits at every update.
- **Ukrainian tone:** the same voice, with a light touch of humor (Viktor asked for it): small ironic remarks
  and idioms, never at the cost of facts.
- **Photos:** ALL diary photos go into the stories, in the place they belong. Photos are loaded from
  Blogger (googleusercontent) URLs. They are not copied into the repo. Exception (Viktor, Nov 2026): site design
  images such as the banner live in `tools/assets/` (`banner-home.webp` 16:7, `banner-strip.webp` 5:1, `viktor.webp` portrait on About me via the page's `portrait:` field, `tile-workshop.webp` and `tile-about.webp` for the Home tiles via `tile_<tab>:` in site.yml). Story photos Viktor sends directly (not on the blog) live in `tools/assets/photos/` (served as `/assets/photos/...`), e.g. the final reef rigging at the end of the Mast story.
- **Diary links:** every chapter links back to its original Blogger post(s).
- **Blogger stays the diary** for now. Later the diary moves into the site, so leave room for a "Diary" section.
- **New topics:** a diary topic that fits no project goes to a "Small projects" catch-all first. Once it has
  about 3+ entries, suggest promoting it to its own project. Viktor decides.
- **CMS:** Viktor has full control (Pages CMS): text, chapters, photos, new projects and sections.
  The story format must stay easy to edit by hand.
- **Updates:** for now Viktor asks ("update the site"); later a scheduled check. For now every update goes
  as a pull request that Viktor reviews; later Claude may publish directly.
- **Google Photos albums (later, when Viktor asks):** the blog page "Irwin 34, Photo Albums" links 26 shared albums
  (History 2021–2026, Interior, Stanchions, Structural repair, Engine compartment, Electrical system, etc.). Viktor wants
  them checked from time to time for new photos and possible new projects. The environment allows the Google Photos hosts,
  but downloading album pages needs Viktor's explicit OK in the session (the safety check blocked it in Nov 2026);
  the fallback is that he copies albums to Google Drive.
- **Launch:** done 14 Nov 2026: noindex off, open to search engines (Google Search Console by Viktor).

## People in the stories (Viktor, Nov 2026)

- Maria: Viktor's wife. Andriy: older son. Viktor: younger son, the same name as his father, so sometimes
  "VicVic" or "Vic" (never "Jr."); he is Viktor's co-captain. Eugene: a friend (named in the Mast story; Viktor
  asked not to name him in Standing rigging).

## Roadmap

1. Source on GitHub (done: first commit).
2. Stories to CMS-friendly Markdown (front matter + readable photo blocks) (done).
3. New build: page per project, EN/UK, photos from Blogger, sitemap, noindex switch (done).
4. GitHub Actions deploys to GitHub Pages (done: .github/workflows/pages.yml).
5. Ukrainian translation of all stories (done).
6. Pages CMS set-up (`.pages.yml`, full access for Viktor) and test.
7. First real diary update as a PR.
8. Go public: sailingvira.com DNS to GitHub Pages, HTTPS, diary.sailingvira.com, noindex off (done 14 Nov 2026); Search Console, link from Blogger.
Later: scheduled updates, auto-publish, diary moves into the site.

## How to work with Viktor

- Ask questions **one at a time**, and wait for the answer before the next.
- Go step by step. Propose, then wait for confirmation before large changes.
- Changes after the first commit go as pull requests. Viktor asked (12 Nov 2026) that Claude merges its own
  pull requests and keeps going; stop and ask only for decisions that are his.

## Repository layout

- `content/sections.yml`: the site sections (`id`, `order`, optional `tab: sailing`, `title.en`, `title.ua`).
- `content/en/projects/<id>.md`: one story per project. The file name is the project id and URL slug.
  - Front matter: `id` (same as the file name; Pages CMS names new files from it), `title`, `search_title` (optional: the headline in Google
    and the browser tab; the page keeps `title`; Viktor approved all 34 in Nov 2026), `section` (a section id), `order` (position inside the section),
    `description` (one line), `cover` (photo URL for the project card), `related` (up to 2 project ids, cards at the end of the story;
    the English file decides, Viktor can edit). Pages in `content/*/pages/` take `search_title` too; Home, Projects and
    Sailing take theirs from `search_titles:` in site.yml. The build adds schema.org JSON-LD (Article + breadcrumbs; Organization + WebSite on Home).
  - Body is plain Markdown:
    - `## Heading` starts a chapter. Text before the first heading is the intro.
    - `### Heading` is a small heading inside a chapter (not a new chapter; chapter links `#cN` count only `##`).
    - `Video: [title](YouTube link)` shows the video playing inside the page (youtube-nocookie embed), title as caption.
    - Paragraphs are separated by a blank line. `- ` is a list item. Inline Markdown works.
    - `![description](url)` is a photo. The description is the alt text and the photo viewer caption, written from
      what the photo shows (`tools/alts.py`). Photos one after another (blank lines allowed) form one gallery.
    - `Diary: [28 May 2022](post url)` links the gallery or paragraph above to its diary post.
      `Story page: [Title](page url)` links to a Blogger story page. Several such lines may follow each other.
      Chapter dates and day numbers come from these links (looked up in `data/sections.json`).
  - Photo URLs are stored at size `s1600`. The build makes the small grid size (`w600`) itself.
- Ukrainian goes in `content/ua/projects/<id>.md` with the same ids (`python3 tools/translate.py merge <id> ua FILE`).
- `data/classified.json`: every post and page of the blog, split into sections (headings), with text,
  photo ids, original photo URLs and the assigned project.
- `data/sections.json`: section key (`s123`) → date, post title, URL, project, photo ids.
- `data/photos.json`: photo id → Blogger photo URL.
- `content/site.yml`: site name, base URL, `noindex` switch, diary and YouTube links, banner photos, home page texts (EN/UK).
  `coffee_url` (Viktor's Buy Me a Coffee page): a coffee box on English project stories, Workshop and the sailing log only
  (not Contact, The Boat or Ukrainian pages; Viktor, Nov 2026), side by side with the feedback box on wide screens,
  and sailingvira.com/coffee/ forwards there. Tips only: no sales tax, no Stripe Tax.
- Search: the build writes `search/index.json` per language (every story chapter and page) and a `/search/` page that searches it in
  the browser (noindex, not in the sitemap); a magnifier icon in the header links to it.
- Videos in stories: Viktor's own YouTube videos from his diary posts sit after the matching diary day as `Video:` lines (Nov 2026: 28 videos; the interior tour sits on The Boat page).
  Videos by other people that he linked as inspiration are not embedded.
- `sailingvira.com/p/` (Dec 2026): QR-code page asking for photos of Vira under sail (email + upload form to Viktor's Drive via
  `tools/apps-script/photo_upload.gs`; on when `photo_upload` in site.yml has the web app URL). Front matter `hidden: true`: direct
  link only (noindex, nofollow, noarchive, nosnippet, noimageindex), not in the sitemap or site search, not linked from any page.
- `tools/build.py`: builds the static site into `site/` (`pip install -r requirements.txt`):
  `/<id>/` and `/ua/<id>/` pages, home pages, sitemap.xml, robots.txt, 404.html. A project without a
  Ukrainian file shows the English text with a note. Styles and the photo viewer are in `tools/assets/`.
- `tools/`: other pipeline scripts used to read new diary posts (see README).
- `tools/sync_upgrades.py`: keeps the Upgrades log (`content/{en,ua}/pages/upgrades.md`) in step with the blog page
  "What is improved vs original?". `check` compares the live page with `data/upgrades_blog.json` (the list as it was
  at the last sync, raw); `save` stores the new copy. Runs once a month as a scheduled Claude task: new or changed
  items go into both pages word for word (typos fixed, UA translated), `updated:` in the front matter is set to the
  blog page's date (shown at the bottom of the page), then a PR that Claude merges.
- `tools/blogger_fix_h1.py` (done 18 Nov 2026): Bing flagged "more than one H1" on diary posts. With Viktor's OK, all 142 of
  245 posts with "Main heading" (<h1>) lines in the text were changed to "Heading" (<h2>) through the Blogger API (dry run now
  shows 0). Blog backed up with Google Takeout first. Pages were fixed by hand. To run it again: a NEW session on the environment
  "Blog irwin34 (Blogger access)", a network secret for host www.googleapis.com (Bearer token from the OAuth Playground, scope
  https://www.googleapis.com/auth/blogger, valid 1 hour); dry run first, then `--one <id>`, then `--all`; remind Viktor to delete the secret.
- `tools/sailing_log.py`: Viktor's sailing log (Google Sheet "Boat dates",
  https://docs.google.com/spreadsheets/d/17d6xNwKSKXRW21_t-V-_qv_YgEjKrWsUt2m98LCfUnQ). When Viktor asks to update the log:
  download the sheet as .xlsx through the Google Drive connector (not into the repo: it holds real crew names), run
  `python3 tools/sailing_log.py FILE.xlsx`, commit `data/sailing_log.json` and `sailing-log/index.html` (template:
  `tools/sailing_log.html`). Crew names are never published: only the number aboard and Viktor's role; the script stops if
  a crew name is left in the notes (add it to `SCRUB`). Its `check:` lines are suspicious cells for Viktor to fix in the sheet.
  Photos (Viktor, Nov 2026): `python3 tools/sailing_log.py photos ALBUM.html` reads a saved shared Google Photos album page
  (first album: "2017-2021 Lake Murray sailing", https://photos.app.goo.gl/LJs4btPbLzcCsg8L8) into `data/sailing_log_photos.json`;
  photos show on the entry of the day they were taken (loaded from Google, not copied). A photo day missing from the sheet
  becomes a photo-only entry (Viktor asked for that): it gets the boat Viktor was sailing on that water then (between its first
  and last sail there), else "Ashore" (a visit). A shared album page holds only its first 300 items: for a bigger album, ask Viktor
  to sort it "Newest first" and read it again. Albums so far: "2017-2021 Lake Murray sailing" (398, read oldest-first and
  newest-first), "2021-2025 Lake Travis sailing" (https://photos.app.goo.gl/Hf4Vat4QyQiGAWVE6, 142),
  "2026-... Galveston Bay Sailing" (https://photos.app.goo.gl/PnXYzAtwvKNbBWmz8, 121).
  Weather (Viktor, Nov 2026): where he wrote no weather, `python3 tools/sailing_log.py weather` fills it from NOAA hourly reports
  of the nearest airport (`STATIONS`; host www.ncei.noaa.gov), cached in `data/sailing_log_weather.json`; the page marks those
  values with ≈ and italics. Open-Meteo was tried first but its free daily limit is used up from this network.
  The build copies it to sailingvira.com/sailing-log/ (public, but hidden from search engines: robots noindex/nofollow/noarchive/noimageindex, not in the sitemap, not linked; robots.txt must keep allowing it so Google can read the noindex) but it is NOT linked from any page yet (Viktor, Nov 2026); English only for now.

# Changelog

## 1.18.0 (2026-12-02): connected events nearby on every map pin
- **Timeline on pin cards:** opening a map pin now lists other pins within 40 km and 30 days either side in time order, with the pin marked and a play mark where there is video. Classic, Dispatch, Atlas and Floor.
- **Code:** new `web/related.js`; pin cards and CSS in all four themes; new test `tests/test_related.py`.

## 1.17.4 (2026-12-02): the last Classic-only blocks in Atlas and Floor
- **Atlas:** Russian losses and Taiwan daily counts, Israel sirens, GPS interference, conflict-zone airspace warnings and internet routing drops now show real data instead of "Not in this theme yet".
- **Floor:** internet routing drops on the Outages board.
- **Code:** `web/outages-view.js` plus the two themes.

## 1.17.3 (2026-12-02): emergency codes, listed ships and satellite ship counts in every theme
- **Dispatch, Atlas and Floor:** aircraft emergency codes (7500, 7600, 7700), ships on sanctions and watch lists, and satellite ship counts per sea now show real data instead of "Not in this theme yet".
- **Code:** `web/outages-view.js` plus the three themes' Air and Sea pages.

## 1.17.2 (2026-12-02): sanctions and threat bulletins in every theme
- **Dispatch, Atlas and Floor:** the sanctions notices (OFAC) and US terrorism advisory block now shows real data instead of "Not in this theme yet".
- **Code:** `web/outages-view.js` plus the three themes' Official pages.

## 1.17.1 (2026-12-02): tsunami and radiation blocks in every theme
- **Dispatch, Atlas and Floor:** Tsunami warnings (NOAA and Japan bulletins) and Radiation (German dose-rate network) now show real data instead of "Not in this theme yet".
- **Code:** `web/outages-view.js` plus the three themes' hazards pages.

## 1.17.0 (2026-12-02): power, mobile, web and cloud, and cable blocks in every theme
- **Dispatch, Atlas and Floor:** the power, mobile network, website and cloud, and undersea cable blocks that said "Not in this theme yet" now show real data, the same as the Classic theme.
- **Code:** new shared `web/outages-view.js`; theme files and CSS updated. The cables block shows the cable count (the feed carries routes, not fault reports).

## 1.16.0 (2026-12-01): translated video posts show their English
- **Translated text shows:** the hide-the-words rule for Telegram and X video posts now applies only while a post is in another language and has no English translation yet. English posts and translated posts show their words, so you read the English translation next to the video.
- **Label:** a translated item says "Translated from Russian" (or whichever language) in its meta line in all four themes, so you know it is a machine translation.
- **Corner button:** it now reads "Untranslated foreign text is hidden. Show it".
- **Code:** `web/media.js` (`GTMedia.foreignText`, `translatedLabel`) and the four themes, which now keep each item's `lang` and `translated` fields.

## 1.15.0 (2026-12-01): X videos play, a Last 24 hours block, and flags on tickers and rows
- **X videos play:** X's video host refuses requests that carry another site's address, which browsers always send for video, so X videos never played. A small same-origin relay (`/api/xv?id=<post id>&i=<n>`) now fetches the file without that address and passes it on, with range requests. It only serves video files that belong to an X post the server has already looked up, from video.twimg.com, so it cannot be used as an open proxy.
- **Last 24 hours (Dispatch front page):** a plain-language summary, counts by theatre, an hourly strip with the overnight hours (8 PM to 8 AM Eastern) marked, and the top events of the day with their video. There is deliberately no comparison with the day before: the sources do not all keep two days of history, so it was misleading.
- **Flags and country names:** the news ticker in all four themes starts each item with the country's flag and name, and so do the entry rows, map popups and Official rows.
- **Fixes:** wire and Telegram countries were not being read by the Dispatch theme; the ticker's video marker is now drawn instead of a character some fonts cannot show.
- **Code:** `web/media.js`, `gt/media_enrich.py`, `server.py`, and the four themes.

## 1.14.0 (2026-12-01): Telegram posts show only the video, and fewer error messages
- **Telegram video only:** a link to a public Telegram post now shows just the post's video (with its preview and playback bar), without Telegram's embed and its text. A new `/api/tgpost?c=<channel>&id=<id>` reads the post's public embed page and returns only the video file and preview image, never the text. Answers are cached, the rate is limited, and private channels are refused.
- **Quieter fallbacks:** a video link that turns out to have no playable video disappears. An item with none shows one line, "Watch on: Telegram · X". The "could not be played here" message now appears only when a real video file fails to load, once per item.
- **Text on:** with the post text switched on, an unresolved Telegram post can still use Telegram's own embed.
- **Code:** `web/media.js`, `gt/media_enrich.py`, `server.py`.

## 1.13.0 (2026-12-01): video posts show just the video, with a playback bar
- **Video-only posts:** a Telegram or X post that has a video shows only its source, time, place and the video; the post's own words (often in another language) are hidden. A small button in the bottom-left corner brings the text back, and the choice is remembered in the browser. Items without a video, and every other source, are unchanged.
- **Playback bar on every video:** video files (Telegram, news wire, X) get a permanent seek bar with the elapsed and total time under them, so progress is visible and draggable even when the browser's own controls fade out, and on phones.
- **Where:** all four themes (Classic, Atlas, Dispatch, Watch Floor).
- **Code:** `web/media.js` (`GTMedia.isPost`, `itemClass`, `textClass`, the toggle and the bar); the themes mark each item and its text.
- **Self-hosted copies:** the optional private pages get the same behaviour.

## 1.12.0 (2026-12-01): videos are embedded with previews
- **Real embeds instead of links:** videos in the news wire, Telegram, map pins and GeoConfirmed now show as players with a preview image (the feed's own thumbnail, or the video's first frame), right where the item is. YouTube shows its thumbnail and plays in a privacy-friendly frame after you press play. X posts show their video, and Telegram, Reddit and TikTok posts show their official embeds. Facebook, Instagram, Bluesky and similar stay a "Watch on <site>" link.
- **Nothing autoplays:** you press play. Only one video plays at a time.
- **Light on long feeds:** embeds load only as they scroll near the screen, at most about 40 at once.
- **Note:** previews and embeds contact the video's host (X, Telegram, Reddit, TikTok, YouTube) when an item scrolls into view.
- **Code:** `web/media.js` rewritten; the feed modules add an optional `poster` (Telegram thumbnails, X thumbnails, wire `media:thumbnail`).
- **Self-hosted copies:** the optional private pages get the same embeds.

## 1.11.0 (2026-12-01): video with news and feed items
- **Video where an item has one:** news wire stories, Telegram posts, map pins and GeoConfirmed rows now carry their video, and every theme (Classic, Atlas, Dispatch, Watch Floor) shows it with the item: a "▶ Video" label, a "Has video" filter, a compact player in lists and a full one in detail views and map popups. The tickers show only a small "▶", and the wall display shows a label with no player.
- **Click to play, nothing before:** the page asks the video's host for nothing until you click. No preview images, no preloading. YouTube plays in a privacy-friendly frame, video files in the browser's own player, and anything else is a "Watch on <site>" link. If a video cannot play (for example an http video on an https page) you get a link to open it at the source.
- **Where the videos come from:** RSS enclosures and embeds in wire stories, the video file in a Telegram post, YouTube and direct-file links in map pins and GeoConfirmed rows, and X posts, which are looked up (at most 40 per refresh, newest first, results cached; `GT_MEDIA_ENRICH=0` turns it off) for a playable file.
- **Code:** new `web/media.js` (the player) and `gt/media_enrich.py` (finding and caching video links); `/api/xpost` gains a `videos` list.
- **Self-hosted copies:** the optional private pages get the same video support, and their calendar and analysis gain more data.

## 1.10.0 (2026-12-01): version bump
- No change to what this copy does; the version moves with new optional private pages on self-hosted copies (charts and a calendar).

## 1.9.0 (2026-12-01): read-aloud on every section
- **Listen buttons:** every section on all four pages (Classic, Atlas, Dispatch, Watch Floor), and each tab on Classic, now has a "Listen" button. It uses the browser's own speech voices (`speechSynthesis`), so it is free, runs on the device and sends nothing anywhere.
- **Natural sound:** it picks the best English voice installed (Premium, Enhanced, Natural or Siri voices first, never novelty voices), reads sentence by sentence at a relaxed pace, and says figures the way a person would ("5.1 percent", "12 basis points", "5.2 trillion dollars").
- **Player:** a small bar appears while it reads, with Stop, speed and voice (saved in the browser). If only basic voices are installed it says how to add a free Premium one on a Mac.
- **Code:** one new file, `web/say.js`, loaded by the four pages. It reads headings, paragraphs, list items and the first rows of each table, up to about 5,000 characters a section.
- **Self-hosted copies:** the optional private pages get the same buttons and a short summary at the top.

## 1.8.2 (2026-11-26): version bump
- No change to what this copy does; the version moves with a layout fix to an optional private page on self-hosted copies.

## 1.8.1 (2026-11-26): version bump
- No change to what this copy does; the version moves with a fix to an optional private module on self-hosted copies.

## 1.8.0 (2026-11-26): optional private pages and routes (hooks only)
- **For self-hosted copies:** the server can now load extra feed modules from a `gt/private/` folder, serve extra routes under `/api/private/`, and list extra page scripts from `web/private/` in `/api/status`. A small loader (`web/themes/private.js`) loads the ones that match the current theme and lets each theme add a tab, link, panel or board for them.
- **Nothing changes where those folders are absent**, which includes this public copy: the loader makes no request and adds nothing.
- **Analyst:** `analyst.py` loads optional `private_*.py` plugins that sit next to it, so an extra analysis job can be added without editing it.

## 1.7.4 (2026-11-26): the news wire covers a full day
- **Server:** the news wire reply used to be cut to the newest 600 stories (about the last 10 hours) although the pages say "last 24 hours". It now carries a full day and more (about 3,600 stories, 38 hours on a busy day), and says how many hours back it reaches (`span_h`). Self-hosted copies that run the wire see this; the Pages copy does not carry the wire.

## 1.7.3 (2026-11-26): ship feed fixes and a full code audit
- **Ships (AIS):** when the provider is slow to answer, the server now tries once more with a longer wait, so a slow handshake no longer costs a whole run. A connection that hears nothing counts as a failure (it used to report "fresh" with no ships). A crash in the ship list is fixed. The pages now say when the ship feed's last refresh failed and how old the newest position is.
- **Server:** one unexpected error can no longer stop every feed from refreshing; cache files are written safely; an empty FAA reply no longer wipes the flight-restriction map. JSON replies are gzip-compressed for clients that ask (the ship feed goes from about 400 KB to 130 KB).
- **Classic:** one bad reply no longer stops the layers after it; the live push reconnects by itself; feed values are escaped and only http(s) addresses become links.
- **Dispatch, Atlas, Watch Floor:** feeds now refresh on their own schedule (ships were loaded once and never again in Dispatch and Atlas); a failed load recovers; Watch Floor's map view buttons load their own data.
- **Analyst (self-hosted copies):** runs every 15 minutes and rewrites its picture when the news feed has moved.
- 8 new test suites.

## 1.7.2 (2026-11-25): a news ticker in every theme; EPA air monitors
- **Ticker in Dispatch, Atlas and Watch Floor,** each in its theme's own look: a paper "Latest" strip, a glass pill over the map, an ops band under the top bar. It carries the 30 newest timed entries the copy has (on this copy: event pins), with pause, hover and keyboard hold, and no movement when the system asks for reduced motion. Classic keeps the ticker it has had since 1.5.0.
- **New source for self-hosted copies:** EPA AirNow air-quality monitors (`gt/airnow.py`, no key needed). Classic shows monitors reading AQI 101 or more as a map layer, with an "Air" tab of counts by category. The data are preliminary and belong to the reporting agencies; read AirNow's Data Exchange Guidelines before you redistribute them. This Pages copy carries it too.

## 1.7.1 (2026-11-25): themes fit the copy they run on; Eastern times read am/pm
- **Fix for copies that carry fewer feeds (such as this GitHub Pages copy):** Dispatch, Atlas and Watch Floor now ask only for the feeds the copy's `api/status` lists. Before, they asked for all of them, the browser logged "404" errors, and Atlas said "Some sources did not answer".
- **Where a feed is not carried,** the page says "Not on this copy." and leaves out controls that would lead nowhere. A self-hosted copy with every feed looks the same as before.
- **Times:** Eastern times read am/pm in every theme (Dispatch used a 24-hour clock). UTC times inside analyst text get the Eastern time beside them in every theme. Eastern is still the default; the Eastern / UTC switch remains.
- **Dispatch:** official statements show a date and time, not a raw timestamp.

## 1.7.0 (2026-11-25): four themes and a theme button
- **Four ways to look at the same data.** A "Theme" button under the version and live status switches between them, and the browser remembers the choice.
  - **Classic:** the page as it was, and still the default.
  - **Dispatch:** a light page that reads like a newspaper. Headline and bottom line first, the map as one figure with five topic switches, the feed grouped by time, eight sections.
  - **Atlas:** a full-screen map with search, nine topic buttons and one panel (Now, Feed, Topics, More).
  - **Watch Floor:** a status board around the map: theatres by level, fronts, alerts, a time-stamped log and feed health, on six boards.
- **How it is built:** a theme is one page at the web root (`index.html`, `dispatch.html`, `atlas.html`, `floor.html`) plus its own folder under `web/themes/`. `web/themes/switch.js` draws the button on every page; `web/themes/open.js` reopens the chosen theme on a plain visit. All URLs stay relative, so a copy served under a sub-path works unchanged.
- **Same rules in every theme:** the three new themes merge the verified-pin sources with the source map's pins the way Classic does, and count the pins near a front line the same way (within 75 km, last 24 and 72 hours).
- **Wall screens:** Dispatch at `#/wall`, Atlas with `?wall=1`, Watch Floor with `?wall`. No theme switches to its wall view by itself.
- **Not everything is in the new themes yet.** Where a part of Classic is missing, the theme says "Not in this theme yet" and offers Classic.
- **Tab title:** it now names the copy: "Ground Truth: GitHub" here, "Ground Truth: Server" on a self-hosted copy, "Ground Truth: Local" on `localhost`. (It replaces "--GitHub" from 1.5.2.)
- **Fix:** warship name labels now switch off with the Ships layer.
- New offline test `tests/test_170_themes.py`.

## 1.6.0 (2026-11-24): battle fronts and map pin icons
- **Battle fronts layer:** the front lines the source map's curator draws, restyled by kind (solid for a line of contact, dashed for a blockade or a supposed front, dotted for a defence line), with one marker per front and a list of the event pins within 75 km in the last 24 and 72 hours. Click a row to go there. These are the curator's lines, not a live trace.
- **Pin icons:** from zoom 4 each event pin carries a small drawing for its kind (strike, aircraft, ship, bridge, rail, power and so on). The server names every icon the source map uses; ferry and bridge pins are no longer "Other".
- `gt/mymaps.py` gives line overlays a `front_kind` and event pins a `glyph`; the page extension is `web/ext/fronts.js` (GTX API 1.5 adds glyph drawing for extensions).
- New offline test `tests/test_160_fronts.py`.

## 1.5.6 (2026-11-23): no Feed row in the future
- A flood alert sorted by its forecast end sat at the top of the Feed as "in 22h". No timed row or map pin now sorts after the moment it was read; the source's own time stays in the row's tooltip.
- A time written as "YYYY-MM-DD HH:MM" is read as UTC, not as the browser's zone.
- The Kyiv-time fallback for air-raid alerts uses the EU daylight-saving rule.

## 1.5.5 (2026-11-21): Cloudflare Radar platform outages and cloud-region anomalies on the websites and AI / cloud layers (self-hosted only)
- **`gt/services.py` 1.1** shows the two kinds of Radar record that 1.5.4 left out:
  - **Platform outages:** one online service going down. Each goes to its provider's layer: websites for services such as Microsoft 365, GitHub or Slack, AI / cloud for cloud providers.
  - **Cloud-region traffic anomalies:** each is pinned at its cloud region's city.
- **No extra requests:** it reads the Radar lists `gt/disruption.py` 1.2 already fetches for the power and cell layers. The same token covers it.
- **No duplicates:** a Radar record is left out when the provider's own status page already shows the same incident (same provider and region, overlapping time, or Radar links that very incident).
- **Popups name the link:** "Radar Cloud Observatory", "Cloudflare's post", or "Linked report" when Radar links the provider's own status page.
- **Not on this copy:** Radar data is CC BY-NC 4.0, and the websites and AI / cloud feeds stay on self-hosted copies only.

## 1.5.4 (2026-11-21): Cloudflare Radar API outage records on the power and cell layers (self-hosted only)
- **Two new sources in `gt/disruption.py` 1.1:** the Cloudflare Radar API's outage annotations and its traffic anomalies, each polled every 15 minutes and shared by the power and cell feeds.
  - Power cuts go on the power layer, mobile-network outages on the cell layer, and the rest in the Internet list. Single-service (PLATFORM) records are left out for now.
  - Each record is pinned at its Ukrainian oblast or Russian region where Radar names one, else at its country. Severity follows Radar's scope (nationwide, regional, one network).
  - Radar's own social posts that repeat an annotation are dropped.
- **Needs a free Cloudflare API token** with Account > Radar > Read. `tools/cfradar-key.sh` saves it, hidden, to `~/.config/cloudflare/radar_token`; a container reads `$GT_SEED/cfradar.key`. Without one, both sources say "not configured" and the feeds carry on.
- **Popups name the link:** "Radar Outage Center", "Radar traffic page" or "Cloudflare's post".
- **Not on this copy:** Radar data is CC BY-NC 4.0, and the power and cell feeds stay on self-hosted copies only.

## 1.5.3 (2026-11-21): outage layers for power, cell networks, websites and AI / cloud (self-hosted only)
- **New modules:** `gt/services.py` and `gt/disruption.py`, plus the page extension `web/ext/outages.js`.
- **Four separate map layers,** each with its own Feed chip:
  - **Power outages:** US county outages from ODIN, Ukraine's grid operator and energy ministry, Taiwan's supply light, South Africa's load-shedding stage and California grid emergencies.
  - **Cell / mobile networks:** mobile-network disruption posts from NetBlocks and Cloudflare Radar, and Russia's regional mobile-internet shutdowns.
  - **Websites / online services:** official status pages.
  - **AI, cloud and datacenters:** official status pages, Cloudflare PoP incidents and datacenter incident headlines.
- **Also new:** an Outages tab, KPIs and source credits.
- **Not on this copy:** none of these sources has a clear licence to republish, so all four feeds run on self-hosted copies only. Here the layers stay empty and the Outages tab says "Not on this copy".
- **Downdetector is not used:** it has no free API, and its terms forbid automated access.

## 1.5.2 (2026-11-21): "--GitHub" in the GitHub Pages tab title
- On GitHub Pages (any `*.github.io` host) the tab and window title reads "Ground Truth --GitHub", so this copy is easy to tell apart from a self-hosted one. A self-hosted copy keeps "Ground Truth".

## 1.5.1 (2026-11-21): date-only rows never in the future; real icon files
- A date-only Feed row sits at the start of its day, but never later than now. A source ahead of the page's zone (Taiwan's defence ministry dates its report in Taiwan time) used to sort up to 4 hours into the future, above every newer item. Its label still names the source's own day, and the tooltip says so.
- The page icon now comes from files beside the page: `favicon.svg`, a 32 px PNG and a 180 px `apple-touch-icon.png`. Before, it was only an inline SVG, which Safari and iOS commonly skip.

## 1.5.0 (2026-11-21): mobile layout, news ticker, resizable sidebars, warships worldwide, more sources, translations
- Phones: two columns in landscape. In portrait, a better map/list split, with the timeline hidden on small screens.
- Popups fit the screen and sit above the map controls.
- The header takes two rows on phones, and its stats strip swipes sideways. Tap targets are larger.
- The rail drawer gets a backdrop, closes on Escape and has a close button. Tabs and source chips scroll sideways.
- The search box is 16 px, so iOS does not zoom. The layout keeps to the safe-area insets.
- Sidebars on a PC: drag either sidebar's inner edge to resize it (double-click resets it); a tab collapses it so the map gets the room. Saved per browser.
- News ticker: a broadcast-style ticker under the header shows the newest Feed items, with flag, country, headline and time since. It updates by itself, holds on hover or focus and scrolls with the wheel. SRC picks its source groups; a pause button and a speed button (0.5x to 3x) sit beside it. All saved per browser.
- Feed rows with a place get a "View on map" button.
- On the public copy the page no longer tries the push stream, and the post-text button is hidden. The public status lists only the feeds the copy carries.
- The ticker runs in category segments, each opened by a coloured category block, strikes first and other news last.
- Warships worldwide: AIS samples listen worldwide and keep military ships wherever they are heard. They are drawn larger with a white outline and labelled from zoom 4.5, and a Military card in the Sea tab lists them by flag.
- News wire: 44 RSS feeds and 30 Google News searches (attacks on Russia and Iran, interceptions, ballistic launches, sirens and drone launches worldwide, Iran and the Middle East). Every Google query is kept under 200 characters, past which Google ignores `when:1d`. Telegram: 14 channels.
- English translations of non-English wire and Telegram items (`gt/translate.py`, `analyst.py translate`). Each one is tagged "EN · from …", with the original in the tooltip.
- The panel's tabs wrap to a second row instead of running past a narrow panel.

## 1.4.3 (2026-11-20): tooltips on a PC
- With a mouse, every element with a title gets a styled tooltip after a short delay, in place of the browser's plain one. Touch screens are left alone, and screen readers still read the title.
- New titles: what each KPI tile counts, each layer's source and freshness, every tab, theatre and category, and the time range buttons.

## 1.4.2 (2026-11-20): every map layer starts on
- The core layers that started off (travel advisories, GDELT, EASA conflict-zone airspace, submarine cables) and the cyber, TFR, GPSJAM and news-volume layers now start on. Their data was already loaded, so the page makes no new requests.

## 1.4.1 (2026-11-20): the time in the title bar, a bigger PC header
- Each Feed row's date, time and time since move into its title bar.
- On a PC (901 px and wider) the header is taller and easier to read, with the clock between the brand and the live light. The KPI strip is centred. Phones keep the compact header.

## 1.4.0 (2026-11-20): a title bar on every Feed item, and the version with a live light
- Every Feed row opens with a bar: flag, country, then the category in the item's colour. Stream items name their country in a new `cc` field (GTX API 1.4). With no country the bar names the sea, the theatre or "Global", and never guesses. Where the system draws no emoji flags, the ISO code shows in a small box. Country names are searchable.
- The header shows the page's version and a live light: Live (push stream connected), Polling, Offline, Public copy or Connecting. Its tooltip gives the reason, the page and server versions, and how many feeds are OK.
- The source map's "Day N" tile leaves the header strip.

## 1.3.0 (2026-11-20): Eastern time by default, and the time since
- Every time shows in Eastern time (EST/EDT) by default, with the time since ("3h ago"; future times read "in 2h"). The header clock or the rail's Times chips switch to UTC, and the choice is saved per browser.
- Date-only items (CENTCOM, UKMTO, OFAC, PLA, losses, CZIB, some map pins) stay on their own day in either zone, and the time filters span that whole day.
- Analyst prose stays in UTC, with the Eastern time beside each "HH:MMZ". The API stays in UTC.
- GTX API 1.3: `when`, `fmtDay`, `zone()`.

## 1.2.0 (2026-11-20): one Feed for every source
- The Feed tab merges the map pins and 17 other sources, newest first, with a chip per source group (Map pins, Official, Maritime, Alerts, Internet, Airspace, Hazards, Cyber, Wire, Telegram). The theatre, time range, brush, category chips and search all apply. It draws 300 rows, then "Show more".
- `web/geo/theatres.json` maps countries to theatres, so items that only name a country follow the theatre filter and can fly the map.
- Tools: `tools/build_theatres.py`, `tools/live_proxy.py` (try a page change against a running instance's API, GET only) and `tools/feed_check.js` (a headless check of the Feed tab).
- Positions and measurements (fire pixels, ships, aircraft, ship-traffic counts, the front line, cables, GPSJAM) stay map layers.

## 1.1.0 (2026-11-20): GPS jamming and spoofing hexes (GPSJAM)
- A map layer of GPSJAM's daily interference hexes: amber where 2–10 % of aircraft are affected, red over 10 %. Popups give the counts and link to GPSJAM.
- h3-js 4.5.0 (Apache-2.0) is vendored in `web/vendor/` to turn H3 cell ids into hexagons, with its hash pinned in the tests. Cells across the antimeridian are kept whole.
- GPSJAM states no licence, so the layer is non-commercial and not on the public copy.

## 1.0.0 (2026-11-20): real time everywhere, all theatres in the brief
- Brief tab: "All sources by theatre", one row per theatre and one column per source (source map, GeoConfirmed, CIR, GDACS, wire, Telegram), built in the page through `GTX.briefColumn` (GTX API 1.1). `/api/brief` is unchanged.
- Official releases (War Department, UK MoD) every 10 min, was 30. CENTCOM keeps its 6 h cache and daily Firecrawl cap.

## 0.13.0 (2026-11-20): strategic signals, airspace, cyber and internet routing
- Signals: tsunami and volcano bulletins (PTWC, NTWC, JMA), Germany's BfS gamma network checked against each station's own baseline, OFAC recent actions and DHS NTAS advisories. A Signals tab and map points.
- Airspace: emergency squawks 7500/7600/7700 worldwide (adsb.lol), FAA temporary flight restrictions with shapes, and GPSJAM's daily feed (drawn from 1.1.0).
- Cyber: CISA KEV, ICS and general advisories, Ransomware.live claims and press-reported attacks, SANS ISC infocon and DDoSia target lists; victim names, domains and target IPs are never stored. RIPEstat routing visibility for 19 watched countries against a 7-day baseline. A Cyber layer and tab, and `/api/cyber_geo`.
- All eight extension modules are now enabled.

## 0.12.0 (2026-11-20): news wire and Telegram
- News wire: 25 publisher RSS feeds and 15 Google News searches, each on its own cadence, 48 h of stories, with the same story from several outlets merged.
- Ten public Telegram channels, read from their web previews every 5 min.
- `gt/placer.py` places stories and posts on countries and a theatre from their text.
- A Wire tab (wire and Telegram lists that follow the theatre, a text filter, "Most covered" and a country filter), a news-volume layer, and `/api/news_geo`.
- Both sources are non-commercial and not on the public copy.

## 0.11.0 (2026-11-20): extension modules, verified pins, natural hazards, push
- Extension modules: `gt/extfeeds.py` loads the modules a release enables. Each module declares its feeds and its sources' terms (`LICENCE`, `ATTRIBUTION`, `PUBLIC_OK`, `NON_COMMERCIAL`), and a module that fails to load never stops the server. Page extensions in `web/ext/` use the `window.GTX` API.
- GeoConfirmed volunteer geolocations worldwide, CIR Eyes on Russia and S2 Underground's Iran kinetic events join the event layer. The source map wins, and duplicate posts are dropped.
- GDACS disaster alerts and EMSC + USGS earthquakes M4+, with explosion types and shallow quakes in watched areas flagged.
- Push: `/api/stream` (Server-Sent Events) tells open pages when a feed changes, with polling as the fallback. `/api/status` gains each feed's interval, a stale flag and the modules, and the Sources tab shows each feed's freshness.
- `/api/digest` for the analyst. Analyst 1.4 reads it, so its pictures draw on non-commercial sources.

## 0.10.0 (2026-11-19): source-map auto-follow
- The curator starts a new My Maps file about weekly and links it from their channel. Ground Truth reads the channel's public RSS feed and follows the newest linked map when its "Day N" is at least the current one, keeping the previous map's pins for 48 h while the new map fills. A hand change of the configured map always wins.
- The rail shows the auto-follow state, and the Feed shows a notice for 12 h after the map moves.
- Map and channel IDs stay private: status and summary carry days, times and flags only.

## 0.9.1 (2026-11-19): source-map freshness
- The Feed tab warns when the source map has had no new pin for 12 h, with the newest pin's time and when Ground Truth last checked the map; the notice turns red when the check is failing. The rail shows the newest pin's age and the last check.

## 0.9.0 (2026-11-19): tankers and commercial shipping
- AIS sampler 1.1: compressed websocket (permessage-deflate), a back-off after HTTP 429, a 30-day vessel registry learnt from static reports (type, IMO, size, destination, ETA, draught), and tanker tracks. Four more areas: Singapore/Malacca, Gibraltar, the Dover Strait and the US Gulf coast. The Gulf and Red Sea boxes are marked "no live receiver coverage".
- Flag state from the MMSI (ITU Maritime Identification Digits).
- IMF PortWatch daily chokepoint transits: 28 chokepoints, tankers per day against the same week a year ago, a 30-day sparkline. About 3 days behind.
- OpenSanctions maritime list marks: sanctioned ships and ships on Ukraine's GUR shadow-fleet list get rings; port-state detentions show in popups and cards.
- Page: tanker icons with headings, tracks, ship filter chips, a chokepoint layer and table, a "Hormuz tankers/day" KPI and a listed-ship card.
- PortWatch and OpenSanctions data are non-commercial: their summary keys are in `server.NON_COMMERCIAL_KEYS`, and the page credits them wherever they appear.

## 0.8.0 (2026-11-18): US embassy alerts
- Alert RSS from 38 US embassies and consulates, classified (departure or closure, shelter, demonstration, weather, health, advisory, security), merged across posts and kept 7 days. Map rings, popups, an Alerts card, and a banner for shelter or departure alerts.

## 0.7.0 (2026-11-18): air-raid and missile alerts
- Israel sirens (Tzeva Adom) and Ukraine, Russia and Poland air-raid alerts (alerts.in.ua), with region shapes, an Alerts tab and a banner. New endpoint `/api/alerts`.

## 0.6.0 (2026-11-16): military aircraft identity
- Aircraft types and operators from hexdb.io, cached per airframe. The registry name beats the transponder designator (a KC-46A sends "B762").
- Role-based silhouette icons: tanker, ISR, fighter, transport, helicopter, tiltrotor, drone, jet, light. Tankers blue, ISR and drones amber, bombers violet, emergencies red.
- Planespotters photos, fetched by the browser with the photographer credited.
- Popups pan into view.
- Summary keys `mil_aircraft_by_role` and `mil_aircraft_notable`.

## 0.5.0 (2026-11-15): Global Fishing Watch ship traffic (analyst 1.3)
- Daily non-fishing ship counts for 4 chokepoints and 6 seas over a year, compared with the same week last year, plus ship lists at chokepoints and AIS-off events. Refreshed every 6 h.
- Data is CC BY-NC 4.0: flagged non-commercial in the summary, with attribution wherever it appears.
- The analyst explains the ship-traffic counts.

## 0.4.0 (2026-11-15): outages, advisories, ships (analyst 1.2)
- IODA internet outages, by country and for watched regions.
- US State Department travel advisories (Level 3–4 map layer and a level-change log).
- War Department releases.
- A second fire satellite (NOAA-21).
- AISStream live ship positions.

## 0.3.1 (2026-11-15): CENTCOM releases
- CENTCOM public releases read through Firecrawl every 6 h, cached, with a per-source daily cap.

## 0.3.0 (2026-11-15): analyst agent (analyst 1.0, 1.1)
- Per-event notes and a whole-picture assessment by Claude, run headless with no tools, posted to a token-gated API and shown escaped.
- 1.1 adds an optional slow mode that expires on its own.

## 0.2.0 (2026-11-15): container
- Runtime image with a supervisor that hot-reloads the app when `VERSION` changes.
- Works behind a reverse-proxy path prefix.

## 0.1.0 (2026-11-15): first prototype
- My Maps ingest, classification, timestamps and archive.
- Live feeds and the watch floor client.

# Tech Conferences & CFP Watch with n8n, Slack, Google Sheets and ICS

An importable **n8n workflow** and matching **GitHub Action** that run the [Tech Conferences Scraper](https://apify.com/benthepythondev/tech-conferences-scraper) Apify Actor, normalize conference dates, track call for papers (CFP) status, skip event keys already seen in the last 365 days, and send new rows to Slack plus Google Sheets. The GitHub Action and Python runner also write an ICS calendar file.

It is built for DevRel and community teams, conference speakers and CFP trackers, event marketers and sponsorship teams, and engineering teams planning attendance. The workflow needs one Apify API token and n8n workflow static data. It needs no database, LLM key or separate scraping code, and confs.tech needs no login or API key because the Actor reads the public conference-data repository.

**Source scope:** the wrapped Actor currently reads the public 2026 JavaScript file (`conferences/2026/javascript.json`) from the [confs.tech conference-data repository](https://github.com/tech-conferences/conference-data), which returned 45 events on 17 December 2026. The latest event in that file ended on 7 December 2026. `includePast` therefore defaults to `true` so an imported workflow reports rows straight away. Set `includePast` to `false` for upcoming-only alerts. The workflow and runner process every row the Actor returns, so their filters, dedupe and delivery work unchanged when the Actor's source file changes.

## What is in this repository

- `workflows/tech-conferences-cfp-watch.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, an HTTP Request node for the Actor, a Code node that normalizes rows, computes status and CFP fields, filters locally and keeps a 365-day seen-event state, a Slack digest, a Split Out node and a Google Sheets append.
- `action.yml` and `scripts/run_tech_conferences.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, apply the same filters and dedupe, and write a JSON array of rows, a plain-text digest and an ICS calendar file.
- `examples/real-run.json`: ten real rows from the live Actor run on 17 December 2026 (run `1Jo5IrcnKqNO1m3xM`, dataset `JR5tsjNv7AZtQaHtz`).
- `examples/input-real-run.json`: the input used for that run (`maxResults: 10`).
- `data/actor.json`: snapshot of the public Apify Store metadata and pricing events, checked by `scripts/generate_snapshot.py --check`.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, the ICS output, the committed real run and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never paste a token into the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/tech-conferences-cfp-watch.json`.
3. Open **Set watch settings** and edit the watch values. The defaults request `maxResults` 100 from the Actor, keep conferences starting within `daysAhead` 365 days, leave `keywords` and `country` empty, set `onlineOnly` and `cfpOpenOnly` false, set `includePast` true, set `onlyNew` true and leave the Slack webhook placeholder to replace.
4. Select your Header Auth credential on **Run Tech Conferences Scraper**.
5. Replace the Slack webhook URL in **Set watch settings** and the Google Sheet ID on **Append to Google Sheets**. Disable either destination node if you only need one.
6. Click **Execute workflow** once to confirm rows, then activate **Daily schedule**.

If the Actor returns only the `no_results` marker, or no row passes the date window, filters or 365-day dedupe, the Code node returns no items and the Slack and Sheets nodes are skipped.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `maxResults` | `100` | Sent to the Actor as `maxResults` (1 to 1000). The current source has 45 rows, so 100 covers all of them. |
| `daysAhead` | `365` | Keeps conferences whose `startdate` is within this many days from today (1 to 3650). Past rows inside the window stay unless `includePast` is false. |
| `keywords` | empty | Comma-separated terms matched case-insensitively against the name, city, country, Twitter and Bluesky fields. Any term matching keeps the row. Leave empty for all conferences. |
| `country` | empty | Case-insensitive text matched against the country field, for example `Germany`, `U.S.A.` or `U.K.`. Leave empty for all countries. |
| `onlineOnly` | `false` | When true, keeps only events whose `online` field is true. |
| `cfpOpenOnly` | `false` | When true, keeps only events with a CFP link and an open or unset CFP deadline. |
| `includePast` | `true` | Keeps already ended events inside the returned rows. Set to false for upcoming-only alerts. |
| `onlyNew` | `true` | Skips event keys delivered in the last `stateDays` days using n8n workflow static data. Set to false to report every matching row on each run and leave the state untouched. |
| `stateDays` | `365` | Days a seen event key stays in the dedupe state (1 to 3650). |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

The HTTP Request node sends only `maxResults` to the Actor input schema. Every other setting is applied in the Code node after the Actor returns rows.

## Output fields

Each matching conference becomes one row with these fields:

| Field | Example from the live run |
|---|---|
| `event_key` | `cityjs-singapore-2026-02-04` |
| `name` | `CityJS Singapore` |
| `url` | `https://singapore.cityjsconf.org` |
| `country` | `Singapore` |
| `city` | `Singapore` |
| `cfpurl` | `https://docs.google.com/forms/d/e/.../viewform` |
| `cocurl` | `https://singapore.cityjsconf.org/coc` |
| `online` | `false` |
| `bluesky` | `cityjsconf.bsky` |
| `enddate` | `2026-02-06` |
| `locales` | `EN` |
| `twitter` | `@cityjsconf` |
| `startdate` | `2026-02-04` |
| `cfpenddate` | `2025-12-31` |
| `days_until` | `-316` (days from the UTC run date to `startdate`, negative when the event already started) |
| `duration_days` | `3` (inclusive days from `startdate` to `enddate`) |
| `status` | `upcoming`, `ongoing` or `past` |
| `cfp_status` | `open`, `closed` or `none` |
| `cfp_days_left` | `-351` (days from the UTC run date to `cfpenddate`, `null` when no deadline is published) |
| `source` | `Tech Conferences Data` |
| `scraped_at` | `2026-12-17T22:43:29.261969+00:00` |

`event_key` is the lowercase ASCII slug of the name plus the start date. The Actor's native fields are preserved as returned; the workflow adds the derived fields and does not invent values the Actor did not return.

## How the 365-day dedupe works

The Code node keeps a map of seen event keys in n8n workflow static data under `techConferencesSeen`. The runner and GitHub Action keep the same map under `seen` in its JSON state file. Values are epoch milliseconds.

- On each run with `onlyNew` true, entries older than `stateDays` are removed, then each filtered event whose `event_key` is not already in the map is returned as new and stamped with the current time.
- Sorting is start date ascending, then name, then `event_key`.
- `no_results` marker rows and empty responses return no items and do not create a Slack or Sheets call.
- Local filters run before dedupe, so an event hidden by a filter is not marked seen until it passes the filters.
- With `onlyNew` false, every matching row is reported and the state is not modified.

The first run reports every returned event as new. Run once to seed the state, then activate the schedule. Dedupe keys are per event, so an event is not re-alerted if its CFP deadline changes. Turn `onlyNew` off or delete the state file to re-read the full list.

## How CFP status is calculated

- `cfp_status` is `none` when the Actor returned no `cfpurl`.
- It is `closed` when a `cfpenddate` is present and earlier than the UTC run date.
- It is `open` when a `cfpurl` is present and the deadline is absent or on or after the UTC run date.
- `cfp_days_left` is the number of days from the UTC run date to `cfpenddate`, negative when the deadline passed, and `null` when no deadline is published.
- `cfpOpenOnly` keeps rows whose `cfp_status` is `open`.

The Actor returns dates as `YYYY-MM-DD` strings. Invalid or missing dates are skipped, and a missing `enddate` falls back to `startdate`.

## How the ICS calendar works

Pass `--ics tech-conferences.ics` to the CLI or set `ics_path` on the GitHub Action. Every returned conference becomes an all-day `VEVENT` with:

- `UID` `<event_key>@confs.tech`
- `DTSTART;VALUE=DATE` the start date
- exclusive `DTEND;VALUE=DATE` one day after `enddate`
- `SUMMARY` the conference name, with commas and semicolons escaped
- `URL` the conference site
- `DESCRIPTION` with city and country, the online flag, the CFP link and deadline when present, the Twitter handle and the Actor attribution link

Long lines are folded at 75 octets with a leading space, and lines end with CRLF. Import or subscribe to the file in any calendar client that supports ICS. The n8n workflow itself delivers Slack and Google Sheets rows; use the GitHub Action or CLI when you also want the calendar file.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Tech conferences and CFP digest

on:
  schedule:
    - cron: "0 8 * * 1"
  workflow_dispatch:

jobs:
  tech-conferences:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: benthepythondev00/tech-conferences-scraper-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          max_results: "100"
          days_ahead: "365"
          keywords: ""
          country: ""
          online_only: "false"
          cfp_open_only: "false"
          include_past: "true"
          only_new: "true"
          state_days: "365"
          state_file: tech-conferences-state.json
          output_path: tech-conferences.json
          ics_path: tech-conferences.ics
      - name: Save the conference state
        if: always()
        run: |
          git config user.name github-actions
          git config user.email github-actions@users.noreply.github.com
          git add tech-conferences-state.json
          git commit -m "chore: update tech conference watch state" || true
          git push
```

The Action writes the JSON array to `output_path`, writes the ICS calendar to `ics_path`, updates `state_file` with delivered event keys, and exposes four outputs: `count`, `digest`, `output_path` and `ics_path`. Use the digest in a Slack or email step. Leave `state_file` empty to disable dedupe.

Run the same runner locally with Python 3.9 or newer:

```bash
APIFY_TOKEN=your_token python3 scripts/run_tech_conferences.py \
  --max-results 100 \
  --days-ahead 365 \
  --keywords "react, graphql" \
  --country "" \
  --state-file tech-conferences-state.json \
  --output tech-conferences.json \
  --ics tech-conferences.ics
```

Add `--dry-run` to print the Actor input, filters and state settings without making a request. Add `--no-include-past` for upcoming-only rows, `--online-only`, `--cfp-open-only`, `--no-only-new` to report every matching row, or `--probe` for live QA calls with the `X-IE-Probe: 1` header.

## Cost

The workflow, Action and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing: a start event plus a per-result event for each conference the Actor saves to its dataset.

As of 17 December 2026, the Apify Store page listed the Actor from `$2.00 per 1,000 results`, and the Free plan event prices were `$0.00005` per run start and `$0.0025` per saved record (about `$2.50` per 1,000 records plus the start event). Higher plans carry lower event prices: Bronze `$0.000045` per start and `$0.00225` per record, Silver `$0.0000425` and `$0.002125`, Gold `$0.00004` and `$0.002`. A run returning all 45 current rows costs about `$0.11255` in event charges on the Free plan plus platform usage; the live 10-row sample run on 17 December 2026 reported `$0.000183` in platform usage and `$0.02505` in Free plan event charges. Check the [Actor page](https://apify.com/benthepythondev/tech-conferences-scraper) for current rates before your first paid run.

Filters and dedupe run after the Actor returns rows, so a scheduled run still pays per row for rows that are later filtered out or already seen. Keep `maxResults` at the smallest size that covers the list, and use a weekly schedule if daily runs cost more than the watch is worth. With the current 45-row source, `maxResults` 100 is the smallest cap that returns every row.

## Data source, terms and attribution

The Actor reads `https://raw.githubusercontent.com/tech-conferences/conference-data/main/conferences/2026/javascript.json` from the [tech-conferences/conference-data](https://github.com/tech-conferences/conference-data) repository behind [confs.tech](https://confs.tech). That repository is crowd sourced and open source; its [LICENSE.md](https://github.com/tech-conferences/conference-data/blob/main/LICENSE.md) is the MIT License, and its [README](https://github.com/tech-conferences/conference-data) describes the event JSON structure. The data covers JavaScript events for 2026 only; organizers add and edit entries through pull requests on that repository.

Dates, CFP deadlines, city names and organizer links can change or be wrong, and the Actor does not re-check each organizer site. Verify dates and deadlines on the event's own `url` before booking travel or submitting a talk. Preserve the returned `url`, `cfpurl`, `cocurl`, `twitter`, `bluesky` and `source` fields when you share rows. This repository wraps the already-listed Apify Actor and adds no new scraping code. It is an independent automation package and is not affiliated with or endorsed by confs.tech or the tech-conferences maintainers.

## Compared with other tech conference tools

| Option | What it offers | How this repository differs |
|---|---|---|
| [Tech Conferences Scraper](https://apify.com/benthepythondev/tech-conferences-scraper) (ours) | From `$2.00` per 1,000 results; 2 total users, 1 monthly user; no ratings; reads the 2026 JavaScript file and returns name, url, country, city, cfpurl, cocurl, online, bluesky, enddate, locales, twitter, startdate, cfpenddate. | This repository adds the importable n8n workflow, GitHub Action, Python runner, local filters, CFP status fields, 365-day event key dedupe, Slack digest, Google Sheets rows and ICS calendar. |
| [Tech Conferences Scraper: Events Calendar and CFP Deadlines](https://apify.com/talcoe/confs-tech-conferences) | From `$4.00` per 1,000 results; 2 total users, 1 monthly user; no ratings; 32 topics and years, country, city, start date and `cfpOpenOnly` filters; stable `id` per topic and notes a conference listed under two topics appears once per topic; no n8n workflow, GitHub Action or ICS calendar. | Ships an importable n8n workflow, GitHub Action, 365-day state file, Slack and Sheets delivery and an ICS calendar; our Actor reads the 2026 JavaScript file only, while talcoe reads 32 topic files across years. |
| [Tech Events & CFP Calendar Scraper](https://apify.com/taroyamada/tech-events-intelligence) | From `$4.00` per 1,000 results; 6 total users, 2 monthly users; no ratings; 20+ topics and a year input, merges duplicate events across topics, sorted by date, optional webhook delivery; its own sample run notes past events are included; no importable n8n workflow, GitHub Action, state file or ICS calendar. | Adds an importable n8n workflow, composite GitHub Action, 365-day event dedupe, offline tests and ICS calendar output; taroyamada covers more topics and years than our 2026 JavaScript Actor. |
| [10times Events Scraper](https://apify.com/zen-studio/10times-events-scraper) | From `$2.79` per 1,000 events on higher plans (Free tiered `$0.00349` per event); 518 total users, 85 monthly users; no ratings; trade shows and exhibitions from 10times.com with 59 fields including organizer contacts, venue details and visitor counts; no CFP deadline tracking, n8n workflow, GitHub Action, state file or ICS calendar. | Focused on tech conferences and CFPs with workflow and calendar delivery; zen-studio has a much wider trade-show catalog, richer event metadata and far more users. |
| [n8n template search](https://api.n8n.io/api/templates/search?search=tech%20conferences) and [GitHub repository search](https://api.github.com/search/repositories?q=tech+conferences+n8n) | On 17 December 2026 the n8n template search returned 46 fuzzy matches for `tech conferences`, none a tech conference scraper or CFP watch, and GitHub repository search for `tech conferences n8n` returned `total_count: 0`. | Provides the first tech-conference n8n workflow, GitHub Action and Python runner package found for the `tech-conferences-scraper` Actor. |

## FAQ

### What does the workflow return?
One row per new conference with `event_key`, `name`, `url`, `country`, `city`, `cfpurl`, `cocurl`, `online`, `bluesky`, `enddate`, `locales`, `twitter`, `startdate`, `cfpenddate`, `days_until`, `duration_days`, `status`, `cfp_status`, `cfp_days_left`, `source` and `scraped_at`. The Slack digest lists new conferences sorted by start date with dates, location, open or closed CFP state and the event link. Google Sheets receives one flat row per conference.

### Is there an n8n workflow for the Tech Conferences Scraper?
Yes. `workflows/tech-conferences-cfp-watch.json` is an importable n8n workflow built around the `benthepythondev/tech-conferences-scraper` Apify Actor. Import it with **Import from File**, attach one Header Auth credential with `Authorization: Bearer YOUR_APIFY_TOKEN`, and edit the watch settings. A composite GitHub Action and Python runner do the same without n8n.

### What conference data does the Actor cover?
The Actor reads the 2026 JavaScript conference file from the public confs.tech conference-data repository. On 17 December 2026 that file had 45 events from 4 February 2026 to 7 December 2026 across 14 countries, with 28 published CFP deadlines and 22 online events. It does not read other topics or other years. Events are community contributed, so check the organizer site before relying on a date or CFP deadline.

### How much does a Tech Conferences Scraper watch run cost?
The workflow, Action and runner code are free under the MIT license. Apify bills the Actor at `$0.00005` per run start plus `$0.0025` per saved record on the Free plan as of 17 December 2026, or about `$0.11255` in event charges for all 45 current rows plus platform usage. Higher plans lower both rates. The [Actor page](https://apify.com/benthepythondev/tech-conferences-scraper) lists current prices.

### Does it need a confs.tech account or API key?
No. The Actor reads a public GitHub JSON file without a confs.tech login or API key. Only your Apify API token is needed to run the Actor.

### How does the 365-day dedupe work?
The Code node stores seen `event_key` values in n8n workflow static data under `techConferencesSeen`; the GitHub Action and CLI store the same map in a JSON state file. Each run prunes entries older than `stateDays` (default 365) and reports only keys that are not in the map. Set `onlyNew` false to report every matching row and leave the state untouched.

### Why did I get no rows?
Either no event passed the date window, keyword, country, online or open-CFP filter, every matching `event_key` was already seen within `stateDays`, or the Actor returned only its `no_results` marker. With the 2026 source and `includePast` false, no rows are upcoming after 7 December 2026. Set `includePast` true to see the full list, widen one filter at a time, or set `onlyNew` false or point at a fresh state file.

### How do I get a calendar file of the conferences?
Use the GitHub Action with `ics_path: tech-conferences.ics` or run `scripts/run_tech_conferences.py --ics tech-conferences.ics`. Each conference becomes an all-day VEVENT with its site URL and CFP deadline in the description. The n8n workflow itself delivers Slack and Google Sheets rows.

### Can I run it without n8n?
Yes. The composite GitHub Action or `scripts/run_tech_conferences.py` runs the same Actor from any GitHub Actions workflow or Python 3.9+ environment, applies the same filters and dedupe, writes the new rows to JSON, prints the same digest and writes an ICS calendar.

### Does it send a Slack message when nothing is new?
No. When there are no new conference rows, the Code node returns no items, so the Slack and Google Sheets nodes are skipped.

### What happens when the Actor request fails?
The Actor returns one `{"status": "no_results"}` marker row when the source has no usable data, and the workflow and runner ignore that marker. In the GitHub Action a failed HTTP request exits non-zero and keeps the previous state file. In n8n a failed HTTP Request node marks the execution failed and stops before the digest nodes.

### Does it look at other conference topics or years?
No. The wrapped Actor reads `conferences/2026/javascript.json` only, so the workflow sees JavaScript events for 2026. Rival Actors such as talcoe and taroyamada accept topic and year inputs and cover more topics; if you need that coverage, use them or wait for the Actor's source configuration to change. This package adds no scraping code of its own.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, input mapping, empty-result and HTTP-failure handling, date normalization, CFP status, local filters, 365-day dedupe and state pruning, digest format, ICS escaping and folding, mock HTTP requests, the committed real run, the listing research and launch plan, prohibited links and the live Actor snapshot.

## Attribution

Built on the **Tech Conferences Scraper** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/tech-conferences-scraper](https://apify.com/benthepythondev/tech-conferences-scraper). Use the Actor page for the live input schema, output schema and pricing. Conference data comes from [confs.tech](https://confs.tech) and the [tech-conferences/conference-data](https://github.com/tech-conferences/conference-data) repository under the MIT License. Every digest ends with `Powered by https://apify.com/benthepythondev/tech-conferences-scraper`.

## License

MIT. See `LICENSE`.

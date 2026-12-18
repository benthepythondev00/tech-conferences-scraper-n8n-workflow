# Listing research: Tech Conferences & CFP Watch with n8n, Slack, Google Sheets and ICS (apify)

Date: 2026-12-17
Store: apify

## Search terms

- `tech conferences`: rank before: #7 of 100 (Apify Store API search, 2026-12-17)
- `tech conferences scraper`: rank before: #1 of 100 (Apify Store API search, 2026-12-17)
- `conference scraper`: rank before: #49 of 100 (Apify Store API search, 2026-12-17)
- `cfp scraper`: rank before: not found of 100 (Apify Store API search, 2026-12-17)
- `tech events`: rank before: not found of 100 (Apify Store API search, 2026-12-17)
- `developer conferences`: rank before: #13 of 100 (Apify Store API search, 2026-12-17)

## Rivals

- [Tech Conferences Scraper: Events Calendar and CFP Deadlines](https://apify.com/talcoe/confs-tech-conferences): "Get upcoming tech conferences with dates, city, country, topic, website and call for papers deadline, filtered by topic, country, city, start date or open CFP, at a fixed price per result."; from $4.00 per 1,000 results; 2 total users, 1 monthly user, 100.0% runs succeeded, no ratings; leads with 32 topics and years, country, city, start date and `cfpOpenOnly` filters, stable `id` per record, and warns that a conference listed under two topics appears once per topic.
- [Tech Events & CFP Calendar Scraper](https://apify.com/taroyamada/tech-events-intelligence): "Find tech conferences and open CFPs by topic: dates, city or online, CFP link and deadline, deduplicated and sorted by date. Covers JavaScript, Python, AI, DevOps and 20+ topics. Export CSV/JSON."; from $4.00 per 1,000 results; 6 total users, 2 monthly users, 100.0% runs succeeded, no ratings; leads with 20+ topics, a year input, automatic duplicate merging, chronological sorting, CFP tracking and optional webhook delivery to Slack, Discord or any HTTP endpoint.
- [10times Events Scraper](https://apify.com/zen-studio/10times-events-scraper): "Extract trade shows, conferences, and exhibitions from 10times.com with 59 data points per event. Filter by city name, industry, date, or keyword. Get organizer contacts, venue details, visitor estimates, exhibitor counts, and full schedules. 1,000 events in under 60 seconds. No account needed."; from $2.79 per 1,000 events on higher plans (Free tiered $0.00349 per event); 518 total users, 85 monthly users, 98.9% runs succeeded, no ratings; leads with trade-show catalog breadth, 59 fields per event, organizer contacts, venue details and audience estimates.
- [Tech Conferences Scraper](https://apify.com/benthepythondev/tech-conferences-scraper): "Collect Tech Conferences Data records and export name, url, country, city, cfpurl, cocurl as structured JSON, CSV or Excel data."; from $2.00 per 1,000 results; 2 total users, 1 monthly user, 100.0% runs succeeded, no ratings; leads with a small `maxResults` input and the 2026 JavaScript conference list with CFP links and deadlines.

## Applied

- Title: `Tech Conferences & CFP Watch with n8n, Slack, Google Sheets and ICS`
- Repository: `benthepythondev00/tech-conferences-scraper-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/tech-conferences-scraper-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Tech Conferences Scraper Apify Actor, normalize dates, compute CFP status, skip event keys seen in the last 365 days, and send new rows to Slack, Google Sheets and an ICS calendar.
- Description: Leads with the concrete output fields (`event_key`, `name`, `url`, `country`, `city`, `cfpurl`, `cocurl`, `online`, `bluesky`, `enddate`, `locales`, `twitter`, `startdate`, `cfpenddate`, `days_until`, `duration_days`, `status`, `cfp_status`, `cfp_days_left`, `source`, `scraped_at`), both delivery paths (n8n and GitHub Action or Python runner), 365-day event key dedupe in static data or a state file, local date, keyword, country, online and open-CFP filters, and dated Apify Free plan cost facts. FAQ answers buyer questions about price, source scope, empty runs, CFP status, calendar output, dedupe and running without n8n. It names the 2026 JavaScript source limit plainly instead of claiming wider coverage.
- Why: No n8n workflow or GitHub Action exists for `tech-conferences-scraper`. GitHub repository search for `tech conferences n8n` returned `total_count: 0` and the n8n template search returned 46 fuzzy matches with no tech conference scraper or CFP watch on 2026-12-17. The closest Actors offer richer topic, year, trade-show or webhook capabilities (`talcoe`, `taroyamada`, `zen-studio`) but none ships an importable workflow with 365-day state, Slack and Sheets delivery, and an ICS calendar. Our Actor is the cheapest of the direct conference Actors at $2.00 per 1,000 results, so the distribution layer is the gap this change fills.

## Feature baseline

- Keyword or topic targeting: baseline (3 of 3 rivals support topic, keyword or location targeting); ours: yes, local keyword matching on name, city, country, Twitter and Bluesky, tested by `test_runner_filters` and `test_code_node_harness`
- Result cap per run: baseline (3 of 3 rivals cap results); ours: yes, `maxResults` 1 to 1000 sent to the Actor, tested by `test_runner_build_input` and `test_http_node_maps_inputs_to_actor`
- Date range filter: baseline (3 of 3 rivals filter by dates or a year); ours: yes, `daysAhead` window, `includePast` and computed `days_until`, `duration_days` and `status`, tested by `test_runner_filters` and `test_code_node_harness`
- Location filter: baseline (2 of 3 rivals filter by country or city: talcoe, zen-studio); ours: yes, case-insensitive `country` filter, tested by `test_runner_filters` and `test_code_node_harness`
- CFP link and deadline in rows: baseline (2 of 3 rivals return CFP link and deadline: talcoe, taroyamada); ours: yes, `cfpurl`, `cfpenddate`, `cfp_status` and `cfp_days_left`, tested by `test_runner_parse_events_real_rows` and `test_code_node_harness`
- Structured event fields (name, dates, city, country, online flag, website URL): baseline (3 of 3 rivals); ours: yes, tested by `test_committed_real_run_and_snapshot` and `test_runner_parse_events_real_rows`
- CFP-open-only filter: differentiator (talcoe has `cfpOpenOnly`; taroyamada and zen-studio do not); ours: yes, tested by `test_runner_filters` and `test_code_node_harness`
- Importable n8n workflow JSON: differentiator (0 of 3 rivals); ours: yes, tested by `test_workflow_shape` and `test_code_node_harness`
- GitHub Action with JSON, digest and ICS: differentiator (0 of 3 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint` and `test_runner_format_ics`
- Cross-run dedupe in workflow state: differentiator (0 of 3 rivals ship workflow state; talcoe exposes a stable id, taroyamada dedupes within a run); ours: yes, 365-day event key state in n8n static data or a JSON state file, tested by `test_runner_filter_new` and `test_code_node_harness`
- Slack digest plus Google Sheets rows: differentiator (taroyamada sends to one webhook URL only; talcoe and zen-studio ship no delivery nodes); ours: yes, configured in the workflow and tested by `test_workflow_shape` and `test_runner_format_digest`
- ICS calendar output: differentiator (0 of 3 rivals); ours: yes, all-day VEVENT per conference with folding and escaping, tested by `test_runner_format_ics`
- Multi-topic and multi-year source coverage: baseline (2 of 3 rivals cover multiple topics and years: talcoe, taroyamada; zen-studio covers trade shows across many industries); ours: missing (the wrapped Actor reads `conferences/2026/javascript.json` only; the workflow processes whatever rows the Actor returns and the README states this limit)
- Rich trade-show metadata (venue, organizer contacts, visitor counts): differentiator (zen-studio returns 59 fields); ours: missing (the Actor returns conference listing fields only)

## AI search (GEO/AEO)

- "Is there an n8n workflow for the Tech Conferences Scraper?": answered by the README intro, the FAQ "Is there an n8n workflow for the Tech Conferences Scraper?" and `workflows/tech-conferences-cfp-watch.json`.
- "How do I monitor tech conferences and CFP deadlines in n8n?": answered by the README intro and "Watch settings" with `daysAhead`, `cfpOpenOnly`, `includePast` and `onlyNew`.
- "What does the Tech Conferences Scraper Actor return?": answered by the README "Output fields" table and the Actor page at https://apify.com/benthepythondev/tech-conferences-scraper.
- "How much does the Tech Conferences Scraper cost per run?": answered by the README "Cost" section with dated Free plan event prices.
- "Does the Tech Conferences Scraper cover topics other than JavaScript or years after 2026?": answered by the README FAQ "Does it look at other conference topics or years?" and the source scope note.
- "How do I export tech conferences to an ICS calendar?": answered by the README "How the ICS calendar works" and FAQ "How do I get a calendar file of the conferences?".

## Rank after live

(day 7 and day 30 reads are appended here by the engine)

# Launch week: Tech Conferences & CFP Watch with n8n, Slack, Google Sheets and ICS (apify)

Date: 2026-12-17

## Day 1

- Run `python3 _marketing/ecosystem/tech-conferences-scraper-n8n/publish.py --publish` after the ship slot and merged PR to create `benthepythondev00/tech-conferences-scraper-n8n-workflow`, push the verified bundle, set topics and create the `v1.0.0` release for the GitHub Action.
- Read back the repository page, release page and raw README, workflow JSON, `action.yml`, runner, examples, listing research and `llms.txt`, then record the asset in `ecosystem_dist` and the route in `organic.record_route`.
- Confirm the live Apify listing at https://apify.com/benthepythondev/tech-conferences-scraper still answers HTTP 200 and returns rows for `{"maxResults": 3}`.

## Day 2-3

- Read GitHub repository traffic (views, clones), stars, forks and release downloads for `tech-conferences-scraper-n8n-workflow`.
- Draft for Ben only: one short factual reply in the n8n community thread asking how to sync upcoming events into a calendar (`https://community.n8n.io/t/how-to-create-a-calendar-software-that-automatically-sync-eventbrite-ticketailor-and-events/27665`), disclosing authorship and linking the repository and the Actor. No unsolicited posts, and no n8n template submission, since n8n template submissions are skipped per Ben 2026-10-06.
- Check the n8n community scraping thread (`https://community.n8n.io/t/scrape-any-website-in-n8n-top-4-methods/258327`) for any question about scheduled conference data; draft a factual reply for Ben only if a genuine question matches.

## Day 4-7

- Compare the Actor run count for `tech-conferences-scraper` with the day 1 baseline (123 total runs, 2 total users, 1 monthly user and 29 successful runs in 30 days on 2026-12-17, including this session's live sample run `1Jo5IrcnKqNO1m3xM`) to check for referral runs and real result rows.
- Refresh `data/actor.json` if Apify pricing or metadata drifts, and re-run `scripts/generate_snapshot.py --check`.
- Answer any GitHub issue with setup problems and fix the workflow JSON if a real import error is reported.

## Measure

- GitHub repository views: at least 50 by day 7
- GitHub clones and release downloads: at least 10 by day 7
- New Apify runs for `tech-conferences-scraper`: at least 1 attributable to the repository by day 7
- Workflow import or CLI failures reported: 0 unresolved by day 7

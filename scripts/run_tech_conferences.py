#!/usr/bin/env python3
"""Run the Tech Conferences Scraper Apify Actor and save conference rows, digest and ICS.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~tech-conferences-scraper/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/tech-conferences-scraper"
DEFAULT_MAX_RESULTS = 100
DEFAULT_DAYS_AHEAD = 365
DEFAULT_INCLUDE_PAST = True
DEFAULT_STATE_DAYS = 365
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def parse_date(value: object) -> date | None:
    text = clean(value)[:10]
    if not DATE_RE.match(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_keywords(keywords: object) -> list[str]:
    raw = keywords if isinstance(keywords, list) else str(keywords or "").split(",")
    terms: list[str] = []
    for entry in raw:
        term = clean(entry)
        if not term:
            continue
        if len(term) > 100:
            raise ValueError("each keyword must be 100 characters or fewer")
        if term.lower() not in [item.lower() for item in terms]:
            terms.append(term)
    if len(terms) > 20:
        raise ValueError("keywords accepts at most 20 terms")
    return terms


def _int_in_range(value: object, *, name: str, low: int, high: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer between {low} and {high}")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be an integer between {low} and {high}") from exc
    if not low <= number <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return number


def build_input(*, max_results: object = DEFAULT_MAX_RESULTS) -> dict:
    return {"maxResults": _int_in_range(max_results, name="max_results", low=1, high=1000)}


def build_filters(
    *,
    days_ahead: object = DEFAULT_DAYS_AHEAD,
    keywords: object = "",
    country: object = "",
    online_only: object = False,
    cfp_open_only: object = False,
    include_past: object = DEFAULT_INCLUDE_PAST,
) -> dict:
    country_text = clean(country)
    if len(country_text) > 120:
        raise ValueError("country must be 120 characters or fewer")
    return {
        "days_ahead": _int_in_range(days_ahead, name="days_ahead", low=1, high=3650),
        "keywords": ",".join(parse_keywords(keywords)),
        "country": country_text,
        "online_only": bool(online_only),
        "cfp_open_only": bool(cfp_open_only),
        "include_past": bool(include_past),
    }


def event_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "event"


def cfp_label(event: dict) -> str:
    status = event.get("cfp_status")
    if status == "open":
        deadline = event.get("cfpenddate")
        return f"CFP open until {deadline}" if deadline else "CFP open"
    if status == "closed":
        deadline = event.get("cfpenddate")
        return f"CFP closed {deadline}" if deadline else "CFP closed"
    return ""


def parse_events(
    response: object,
    *,
    days_ahead: int = DEFAULT_DAYS_AHEAD,
    keywords: object = "",
    country: object = "",
    online_only: bool = False,
    cfp_open_only: bool = False,
    include_past: bool = DEFAULT_INCLUDE_PAST,
    today: date | str | None = None,
) -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    flat: list[object] = []
    for row in rows:
        if isinstance(row, list):
            flat.extend(row)
        else:
            flat.append(row)
    if today is None:
        today = datetime.now(timezone.utc).date()
    elif isinstance(today, str):
        today = date.fromisoformat(today)
    cutoff = today + timedelta(days=int(days_ahead))
    terms = [term.lower() for term in parse_keywords(keywords)]
    country_filter = clean(country).lower()
    seen_keys: set[str] = set()
    events: list[dict] = []
    for row in flat:
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        name = clean(row.get("name")) or clean(row.get("title"))
        start_date = parse_date(row.get("startdate")) or parse_date(row.get("startDate"))
        if not name or start_date is None:
            continue
        end_date = parse_date(row.get("enddate")) or parse_date(row.get("endDate")) or start_date
        if end_date < start_date:
            end_date = start_date
        key = f"{event_slug(name)}-{start_date.isoformat()}"
        if key in seen_keys:
            continue
        if not include_past and end_date < today:
            continue
        if start_date > cutoff:
            continue
        city = clean(row.get("city"))
        country_name = clean(row.get("country"))
        if country_filter and country_filter not in country_name.lower():
            continue
        online = row.get("online") is True or clean(row.get("online")).lower() == "true"
        if online_only and not online:
            continue
        cfpurl = clean(row.get("cfpurl")) or clean(row.get("cfpUrl"))
        cfpend_date = parse_date(row.get("cfpenddate")) or parse_date(row.get("cfpEndDate"))
        cfpenddate = cfpend_date.isoformat() if cfpend_date else ""
        if not cfpurl:
            cfp_status = "none"
            cfp_days_left = None
        elif cfpend_date is not None and cfpend_date < today:
            cfp_status = "closed"
            cfp_days_left = (cfpend_date - today).days
        else:
            cfp_status = "open"
            cfp_days_left = (cfpend_date - today).days if cfpend_date else None
        if cfp_open_only and cfp_status != "open":
            continue
        twitter = clean(row.get("twitter"))
        bluesky = clean(row.get("bluesky"))
        if terms:
            haystack = " ".join((name, city, country_name, twitter, bluesky)).lower()
            if not any(term in haystack for term in terms):
                continue
        seen_keys.add(key)
        if end_date < today:
            status = "past"
        elif start_date > today:
            status = "upcoming"
        else:
            status = "ongoing"
        events.append({
            "event_key": key,
            "name": name,
            "url": clean(row.get("url")),
            "country": country_name,
            "city": city,
            "cfpurl": cfpurl,
            "cocurl": clean(row.get("cocurl")) or clean(row.get("cocUrl")),
            "online": online,
            "bluesky": bluesky,
            "enddate": end_date.isoformat(),
            "locales": clean(row.get("locales")),
            "twitter": twitter,
            "startdate": start_date.isoformat(),
            "cfpenddate": cfpenddate,
            "days_until": (start_date - today).days,
            "duration_days": (end_date - start_date).days + 1,
            "status": status,
            "cfp_status": cfp_status,
            "cfp_days_left": cfp_days_left,
            "source": clean(row.get("source")) or "Tech Conferences Data",
            "scraped_at": clean(row.get("scraped_at")),
        })
    events.sort(key=lambda item: (item["startdate"], item["name"].lower(), item["event_key"]))
    return events


def load_state(path: object) -> dict:
    text = clean(path)
    if not text:
        return {"seen": {}}
    state_path = pathlib.Path(text)
    if not state_path.is_file():
        return {"seen": {}}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {"seen": {}}
    seen = data.get("seen") if isinstance(data, dict) else None
    if not isinstance(seen, dict):
        return {"seen": {}}
    return {"seen": {str(key): value for key, value in seen.items() if isinstance(value, (int, float))}}


def filter_new(
    events: list[dict],
    state: dict,
    *,
    now_ms: int | None = None,
    days: int = DEFAULT_STATE_DAYS,
) -> tuple[list[dict], dict]:
    now = int(now_ms if now_ms is not None else datetime.now(timezone.utc).timestamp() * 1000)
    cutoff = now - int(days) * 24 * 60 * 60 * 1000
    seen = {
        str(key): int(value)
        for key, value in (state.get("seen") or {}).items()
        if isinstance(value, (int, float)) and value >= cutoff
    }
    fresh: list[dict] = []
    for event in events:
        key = event["event_key"]
        if not key or key in seen:
            continue
        seen[key] = now
        fresh.append(event)
    return fresh, {"seen": seen}


def save_state(path: object, state: dict) -> None:
    text = clean(path)
    if not text:
        return
    state_path = pathlib.Path(text)
    if state_path.parent and not state_path.parent.exists():
        state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def format_digest(
    events: list[dict],
    *,
    days_ahead: int = DEFAULT_DAYS_AHEAD,
    include_past: bool = DEFAULT_INCLUDE_PAST,
) -> str:
    if not events:
        return "Tech conferences: 0 new conferences"
    plural = "conference" if len(events) == 1 else "conferences"
    scope = [f"next {days_ahead} days"] + (["include past"] if include_past else [])
    header = f"Tech conferences: {len(events)} new {plural} ({' | '.join(scope)})"
    lines: list[str] = []
    for index, event in enumerate(events, start=1):
        dates = event["startdate"] if event["startdate"] == event["enddate"] else f"{event['startdate']} to {event['enddate']}"
        location = ", ".join(part for part in (event.get("city"), event.get("country")) if part)
        meta = [
            dates,
            location,
            "Online" if event.get("online") else "",
            cfp_label(event),
            event.get("url") or "",
        ]
        lines.append(f"{index}. {event['name']}\n" + " | ".join(part for part in meta if part))
    return header + "\n\n" + "\n\n".join(lines) + f"\n\nPowered by {ACTOR_URL}"


def _escape_ics(value: object) -> str:
    text = clean(value)
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def _fold_ics_line(line: str, limit: int = 75) -> str:
    out: list[str] = []
    current = ""
    size = 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > limit:
            out.append(current)
            current = " " + char
            size = 1 + width
        else:
            current += char
            size += width
    out.append(current)
    return "\r\n".join(out)


def format_ics(events: list[dict], *, dtstamp: str | None = None) -> str:
    stamp = dtstamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//tech-conferences-scraper-n8n//EN",
        "CALSCALE:GREGORIAN",
    ]
    for event in events:
        start = parse_date(event.get("startdate"))
        if start is None:
            continue
        end = parse_date(event.get("enddate")) or start
        if end < start:
            end = start
        location = ", ".join(part for part in (event.get("city"), event.get("country")) if part)
        description = []
        if location:
            description.append(location)
        if event.get("online"):
            description.append("Online")
        if event.get("cfpurl"):
            cfp = event["cfpurl"]
            if event.get("cfpenddate"):
                cfp += f" (deadline {event['cfpenddate']})"
            description.append("CFP: " + cfp)
        if event.get("twitter"):
            description.append("Twitter: " + event["twitter"])
        description.append("Powered by " + ACTOR_URL)
        block = [
            "BEGIN:VEVENT",
            f"UID:{event['event_key']}@confs.tech",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{start.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{(end + timedelta(days=1)).strftime('%Y%m%d')}",
            "SUMMARY:" + _escape_ics(event.get("name")),
        ]
        if event.get("url"):
            block.append("URL:" + clean(event["url"]))
        block.append("DESCRIPTION:" + _escape_ics("; ".join(description)))
        block.append("END:VEVENT")
        lines.extend(block)
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold_ics_line(line) for line in lines) + "\r\n"


def request_events(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "tech-conferences-scraper-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<TECH_CONFERENCES_EOF\n{value}\nTECH_CONFERENCES_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Tech Conferences Scraper Actor and save conferences.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("TECH_CONFERENCES_APIFY_TOKEN"))
    parser.add_argument("--max-results", type=int, default=env_int("TECH_CONFERENCES_MAX_RESULTS", DEFAULT_MAX_RESULTS))
    parser.add_argument("--days-ahead", type=int, default=env_int("TECH_CONFERENCES_DAYS_AHEAD", DEFAULT_DAYS_AHEAD))
    parser.add_argument("--keywords", default=os.environ.get("TECH_CONFERENCES_KEYWORDS", ""))
    parser.add_argument("--country", default=os.environ.get("TECH_CONFERENCES_COUNTRY", ""))
    parser.add_argument("--online-only", action=argparse.BooleanOptionalAction, default=env_bool("TECH_CONFERENCES_ONLINE_ONLY", False))
    parser.add_argument("--cfp-open-only", action=argparse.BooleanOptionalAction, default=env_bool("TECH_CONFERENCES_CFP_OPEN_ONLY", False))
    parser.add_argument("--include-past", action=argparse.BooleanOptionalAction, default=env_bool("TECH_CONFERENCES_INCLUDE_PAST", DEFAULT_INCLUDE_PAST))
    parser.add_argument("--only-new", action=argparse.BooleanOptionalAction, default=env_bool("TECH_CONFERENCES_ONLY_NEW", True))
    parser.add_argument("--state-days", type=int, default=env_int("TECH_CONFERENCES_STATE_DAYS", DEFAULT_STATE_DAYS))
    parser.add_argument("--state-file", default=os.environ.get("TECH_CONFERENCES_STATE_FILE", ""))
    parser.add_argument("--output", default=os.environ.get("TECH_CONFERENCES_OUTPUT_PATH", "tech-conferences.json"))
    parser.add_argument("--ics", default=os.environ.get("TECH_CONFERENCES_ICS_PATH", ""))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("TECH_CONFERENCES_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and filters without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(max_results=args.max_results)
        filters = build_filters(
            days_ahead=args.days_ahead,
            keywords=args.keywords,
            country=args.country,
            online_only=args.online_only,
            cfp_open_only=args.cfp_open_only,
            include_past=args.include_past,
        )
        if not 1 <= args.state_days <= 3650:
            raise ValueError("state_days must be between 1 and 3650")
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "endpoint": args.endpoint,
            "input": payload,
            "filters": filters,
            "only_new": args.only_new,
            "state_file": args.state_file,
            "state_days": args.state_days,
            "ics": args.ics,
        }, indent=2))
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_events(args.endpoint, payload, args.token, probe=args.probe)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    events = parse_events(response, **filters)
    if args.only_new and args.state_file:
        events, state = filter_new(events, load_state(args.state_file), days=args.state_days)
        save_state(args.state_file, state)
    digest = format_digest(events, days_ahead=filters["days_ahead"], include_past=filters["include_past"])
    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(events, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ics_path = ""
    if args.ics:
        ics_file = pathlib.Path(args.ics)
        if ics_file.parent and not ics_file.parent.exists():
            ics_file.parent.mkdir(parents=True, exist_ok=True)
        ics_file.write_text(format_ics(events), encoding="utf-8")
        ics_path = str(ics_file)

    print(digest)
    print(f"\nSaved {len(events)} conference rows to {output_path}")
    if ics_path:
        print(f"Saved ICS calendar to {ics_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(events)),
                "digest": digest,
                "output_path": str(output_path),
                "ics_path": ics_path,
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

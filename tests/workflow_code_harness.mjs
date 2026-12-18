import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'tech-conferences-cfp-watch.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.type === 'n8n-nodes-base.code');
assert.ok(node, 'workflow must contain the Code node');
assert.equal(node.name, 'Filter conferences and build digest');
const code = node.parameters.jsCode;

const realRows = JSON.parse(
  fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8')
);

const settings = {
  maxResults: 100,
  daysAhead: 365,
  keywords: '',
  country: '',
  onlineOnly: false,
  cfpOpenOnly: false,
  includePast: true,
  onlyNew: true,
  stateDays: 365,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

const today = new Date().toISOString().slice(0, 10);
const shift = (days) => new Date(Date.parse(today + 'T00:00:00Z') + days * 86400000).toISOString().slice(0, 10);
const dayDiff = (a, b) => Math.round((Date.parse(a + 'T00:00:00Z') - Date.parse(b + 'T00:00:00Z')) / 86400000);

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

// First run: all ten live rows are new, sorted by start date, fields normalized.
const state1 = {};
const first = runCode(realRows, state1);
assert.equal(first.length, 1, 'first run returns one digest item');
assert.equal(first[0].json.count, 10);
assert.equal(first[0].json.subject, 'Tech conferences: 10 new conferences');
const keys = first[0].json.conferences.map((event) => event.event_key);
assert.deepEqual(keys, [
  'cityjs-singapore-2026-02-04',
  'cityjs-new-delhi-2026-02-12',
  'ai-coding-summit-2026-02-26',
  'vuejs-amsterdam-2026-03-12',
  'javascript-angular-days-2026-03-16',
  'react-advanced-canada-2026-03-24',
  'node-congress-2026-03-26',
  'react-paris-2026-03-26',
  'cityjs-london-2026-04-08',
  'jsdays-2026-04-14',
]);

const singapore = first[0].json.conferences[0];
assert.equal(singapore.name, 'CityJS Singapore');
assert.equal(singapore.url, 'https://singapore.cityjsconf.org');
assert.equal(singapore.country, 'Singapore');
assert.equal(singapore.city, 'Singapore');
assert.equal(singapore.online, false);
assert.equal(singapore.startdate, '2026-02-04');
assert.equal(singapore.enddate, '2026-02-06');
assert.equal(singapore.cfpenddate, '2025-12-31');
assert.ok(singapore.cfpurl.startsWith('https://docs.google.com/forms/'));
assert.equal(singapore.cocurl, 'https://singapore.cityjsconf.org/coc');
assert.equal(singapore.twitter, '@cityjsconf');
assert.equal(singapore.bluesky, 'cityjsconf.bsky');
assert.equal(singapore.locales, 'EN');
assert.equal(singapore.days_until, dayDiff('2026-02-04', today));
assert.equal(singapore.duration_days, 3);
assert.equal(singapore.cfp_status, 'closed');
assert.equal(singapore.cfp_days_left, dayDiff('2025-12-31', today));
assert.equal(singapore.source, 'Tech Conferences Data');
assert.ok(singapore.scraped_at.startsWith('2026-12-17T22:43:29'));

const aiCoding = first[0].json.conferences[2];
assert.equal(aiCoding.online, true);
assert.equal(aiCoding.country, '');
assert.equal(aiCoding.city, '');
assert.equal(aiCoding.duration_days, 2);
assert.equal(aiCoding.cfp_status, 'closed');

const angularDays = first[0].json.conferences[4];
assert.equal(angularDays.name, 'JavaScript & Angular Days');
assert.equal(angularDays.cfp_status, 'none');
assert.equal(angularDays.cfpenddate, '');
assert.equal(angularDays.cfp_days_left, null);
assert.equal(angularDays.online, true);

assert.ok(first[0].json.digest.startsWith('Tech conferences: 10 new conferences (next 365 days | include past)'));
assert.ok(first[0].json.digest.includes('CityJS Singapore'));
assert.ok(first[0].json.digest.includes('2026-02-04 to 2026-02-06 | Singapore, Singapore | CFP closed 2025-12-31 | https://singapore.cityjsconf.org'));
assert.ok(first[0].json.digest.includes('JavaScript & Angular Days'));
assert.equal(first[0].json.digest.endsWith('Powered by https://apify.com/benthepythondev/tech-conferences-scraper'), true);
assert.equal(first[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(Object.keys(state1.techConferencesSeen).length, 10);
assert.ok(state1.techConferencesSeen['cityjs-singapore-2026-02-04'] > 0);

// Second run with the same rows: no new events, nothing sent.
const second = runCode(realRows, state1);
assert.deepEqual(second, [], 'second run returns no items');
assert.equal(Object.keys(state1.techConferencesSeen).length, 10);

// Third run: one new upcoming event with an open CFP, one no_results marker and one seen row.
const newRow = {
  name: 'Future Summit',
  url: 'https://future-summit.example/',
  country: 'Germany',
  city: 'Berlin',
  cfpurl: 'https://future-summit.example/cfp',
  cocurl: 'https://future-summit.example/coc',
  online: true,
  bluesky: '',
  enddate: shift(32),
  locales: 'EN',
  twitter: '@futuresummit',
  startdate: shift(30),
  cfpenddate: shift(10),
  source: 'Tech Conferences Data',
  scraped_at: '2026-12-17T23:00:00+00:00',
};
const third = runCode([{ status: 'no_results' }, realRows[0], newRow], state1);
assert.equal(third.length, 1);
assert.equal(third[0].json.count, 1);
const fresh = third[0].json.conferences[0];
assert.equal(fresh.event_key, `future-summit-${shift(30)}`);
assert.equal(fresh.days_until, 30);
assert.equal(fresh.duration_days, 3);
assert.equal(fresh.status, 'upcoming');
assert.equal(fresh.cfp_status, 'open');
assert.equal(fresh.cfp_days_left, 10);
assert.equal(fresh.online, true);
assert.ok(third[0].json.digest.includes('CFP open until ' + shift(10)));
assert.ok(state1.techConferencesSeen[`future-summit-${shift(30)}`] > 0);

// Local filters: keyword, country, online and open CFP.
const byKeyword = runCode(realRows, {}, { ...settings, keywords: 'react' });
assert.deepEqual(
  byKeyword[0].json.conferences.map((event) => event.event_key),
  ['react-advanced-canada-2026-03-24', 'react-paris-2026-03-26']
);
const byCountry = runCode(realRows, {}, { ...settings, country: 'germany' });
assert.deepEqual(byCountry[0].json.conferences.map((event) => event.event_key), ['javascript-angular-days-2026-03-16']);
const onlineOnly = runCode(realRows, {}, { ...settings, onlineOnly: true });
assert.equal(onlineOnly[0].json.count, 6);
assert.ok(onlineOnly[0].json.conferences.every((event) => event.online === true));
const noOpenCfp = runCode(realRows, {}, { ...settings, cfpOpenOnly: true });
assert.deepEqual(noOpenCfp, []);
const openCfp = runCode([newRow, realRows[0]], {}, { ...settings, cfpOpenOnly: true });
assert.deepEqual(openCfp[0].json.conferences.map((event) => event.name), ['Future Summit']);

// Date window: daysAhead keeps future rows only inside the window; includePast false drops ended events.
const farRow = { ...newRow, name: 'Far Future Summit', startdate: shift(400), enddate: shift(401), cfpenddate: '' };
const windowed = runCode([newRow, farRow], {}, { ...settings, daysAhead: 365 });
assert.deepEqual(windowed[0].json.conferences.map((event) => event.name), ['Future Summit']);
const upcomingOnly = runCode([newRow, ...realRows], {}, { ...settings, includePast: false });
if (today > '2026-04-14') {
  assert.deepEqual(upcomingOnly[0].json.conferences.map((event) => event.name), ['Future Summit']);
  assert.equal(upcomingOnly[0].json.digest.includes('include past'), false);
} else {
  assert.ok(upcomingOnly[0].json.conferences.some((event) => event.name === 'Future Summit'));
}

// onlyNew false reports all matching rows and leaves the state alone.
const untouched = { techConferencesSeen: { 'old-key': 1 } };
const reportedAll = runCode(realRows, untouched, { ...settings, onlyNew: false });
assert.equal(reportedAll[0].json.count, 10);
assert.deepEqual(untouched.techConferencesSeen, { 'old-key': 1 });

// State entries older than stateDays are pruned, recent ones stay.
const pruneState = {
  techConferencesSeen: {
    'cityjs-singapore-2026-02-04': Date.now() - 2 * 86400000,
    'old-event': Date.now() - 400 * 86400000,
  },
};
const pruned = runCode([realRows[0], realRows[1]], pruneState, { ...settings, stateDays: 365 });
assert.equal(pruned[0].json.count, 1);
assert.equal(pruned[0].json.conferences[0].event_key, 'cityjs-new-delhi-2026-02-12');
assert.ok(pruneState.techConferencesSeen['cityjs-singapore-2026-02-04'], 'recent seen key kept');
assert.equal('old-event' in pruneState.techConferencesSeen, false, 'stale seen key pruned');
assert.ok(pruneState.techConferencesSeen['cityjs-new-delhi-2026-02-12']);

// Empty input, missing fields and only a no_results marker produce no items.
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);
assert.deepEqual(runCode([{ name: '', startdate: '2026-02-04' }, { name: 'No date' }], {}), []);
assert.deepEqual(runCode([{ name: 'Bad date', startdate: '2026-02-30' }], {}), []);
// Duplicate rows keep the first occurrence only.
const dup = runCode([realRows[0], { ...realRows[0], url: 'https://duplicate.example/' }], {});
assert.equal(dup[0].json.count, 1);
assert.equal(dup[0].json.conferences[0].url, 'https://singapore.cityjsconf.org');

// Nested list responses are flattened like the HTTP Request node output.
const nested = runCode([realRows.slice(0, 2), realRows.slice(2, 3)], {});
assert.equal(nested[0].json.count, 3);

console.log('all checks passed');

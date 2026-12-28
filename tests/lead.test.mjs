import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {submitLead, GHL_API, MIN_FILL_MS} from '../netlify/lib/lead.mjs';
import {createLeadHandler, createRateLimiter} from '../netlify/lib/lead-http.mjs';

// These tests post without a Turnstile token; keep a build's real TURNSTILE_SECRET_KEY
// (Netlify sets it for production builds) from switching the human check on here.
delete process.env.TURNSTILE_SECRET_KEY;

const expectedSubmission = "John Crawford form submission: Website lead\nSource: Website: Contact page\nName: Ada Lovelace\nPhone: +18185550142\nEmail: ada@example.com\nProduct interest: Shutters\nZIP code: 91364\nI’d like to schedule: Showroom visit\nMessage: Three bedroom windows.\nPrefer mornings.\nService SMS opt-in: No\nPromotional SMS opt-in: No\nSMS consent captured 2026-11-25T17:30:00.000Z from /contact/";
const now = () => new Date('2026-11-25T17:30:00.000Z');
const env = {GHL_PRIVATE_TOKEN: 'pit-test', GHL_LOCATION_ID: 'loc-test'};
const person = {name: 'Ada Lovelace', phone: '818-555-0142', email: 'Ada@Example.com', website: '', elapsedMs: MIN_FILL_MS + 500};
const contact = (extra = {}) => ({
  form: 'contact', page: '/contact/', ...person, product: 'shutters', 'postal-code': '91364',
  'appointment-type': 'showroom', message: 'Three bedroom windows.\nPrefer mornings.', ...extra,
});
const repair = (extra = {}) => ({
  form: 'repair', page: '/services/blind-shade-repair/', ...person, problem: 'Cord snapped on a cellular shade.',
  'purchased-when': '', 'purchased-from': 'Costco', 'postal-code': '91367', ...extra,
});

// Records every GHL call and answers the upsert with a contact id.
function ghl({upsert = {status: 200, body: {contact: {id: 'c-1'}}}, note = {status: 201}} = {}) {
  const calls = [];
  const fetcher = async (url, init) => {
    calls.push({url, init, body: JSON.parse(init.body)});
    const answer = url.endsWith('/notes') ? note : upsert;
    if (answer instanceof Error) throw answer;
    return new Response(JSON.stringify(answer.body ?? {}), {status: answer.status});
  };
  return {calls, fetcher};
}
const noteOf = calls => calls.find(call => call.url.endsWith('/notes')).body.body;
const tagsOf = calls => calls.find(call => call.url === `${GHL_API}/contacts/c-1/tags`).body.tags;

test('a contact-page lead maps each answer once and keeps the complete workflow note', async () => {
  const {calls, fetcher} = ghl();
  const result = await submitLead(contact(), {fetcher, env, now});
  assert.deepEqual(result, {status: 200, body: {success: true, contactId: 'c-1'}});
  assert.equal(calls[0].url, `${GHL_API}/contacts/upsert`);
  assert.deepEqual(calls[0].body, {
    locationId: 'loc-test', firstName: 'Ada', lastName: 'Lovelace', phone: '+18185550142', email: 'ada@example.com',
    source: 'Website: Contact page', postalCode: '91364',
    customFields: [
      {id: 'INk19lHx5XU2HQQhdFNQ', fieldValue: expectedSubmission},
      {id: '2I2MvrMS6CKqDxaKLzYv', fieldValue: 'Shutters'},
      {id: 'SKg45GOfgzh35A9YFPXF', fieldValue: 'Showroom visit'},
      {id: 'FrUjsXAor23MmsUeT3c4', fieldValue: 'Three bedroom windows.\nPrefer mornings.'},
    ],
  });
  assert.deepEqual(tagsOf(calls), ['website-lead', 'showroom-appointment']);
  assert.equal(noteOf(calls), expectedSubmission);
});

// A stand-in for GHL's documented behaviour: tags in an upsert replace the contact's list,
// the tags call adds to it.
test('a returning contact keeps the tags it already had', async () => {
  let saved = ['customer', 'sms-transactional-opt-in'];
  const fetcher = async (url, init) => {
    const body = JSON.parse(init.body);
    if (url.endsWith('/contacts/upsert') && body.tags) saved = body.tags;
    if (url.endsWith('/tags')) saved = [...new Set([...saved, ...body.tags])];
    return Response.json({contact: {id: 'c-1'}});
  };
  assert.equal((await submitLead(contact(), {fetcher, env, now})).status, 200);
  assert.deepEqual(saved, ['customer', 'sms-transactional-opt-in', 'website-lead', 'showroom-appointment']);
});

test('all product choices save their readable label in the same Product interest field', async () => {
  for (const [value, label] of Object.entries({
    shades: 'Shades', blinds: 'Blinds', shutters: 'Shutters', drapery: 'Drapery',
    'motorized-shades': 'Motorized shades', 'not-sure': 'Not sure yet',
  })) {
    const {calls, fetcher} = ghl();
    assert.equal((await submitLead(contact({product: value}), {fetcher, env})).status, 200);
    const fields = calls[0].body.customFields;
    assert.deepEqual(fields.filter(field => field.id === '2I2MvrMS6CKqDxaKLzYv'), [
      {id: '2I2MvrMS6CKqDxaKLzYv', fieldValue: label},
    ]);
    assert.equal(new Set(fields.map(field => field.id)).size, fields.length);
    assert.match(noteOf(calls), new RegExp(`Product interest: ${label}\\n`));
  }
});

test('both appointment choices map to the existing radio field and keep their routing tag', async () => {
  for (const [value, label, tag] of [
    ['in-home', 'Free in-home consultation', 'in-home-consultation'],
    ['showroom', 'Showroom visit', 'showroom-appointment'],
  ]) {
    const {calls, fetcher} = ghl();
    assert.equal((await submitLead(contact({'appointment-type': value}), {fetcher, env})).status, 200);
    assert.deepEqual(calls[0].body.customFields.find(field => field.id === 'SKg45GOfgzh35A9YFPXF'), {
      id: 'SKg45GOfgzh35A9YFPXF', fieldValue: label,
    });
    assert.deepEqual(tagsOf(calls), ['website-lead', tag]);
  }
});

test('an omitted appointment choice does not clear an existing contact preference', async () => {
  for (const value of [undefined, '', '   ']) {
    const {calls, fetcher} = ghl();
    assert.equal((await submitLead(contact({'appointment-type': value}), {fetcher, env})).status, 200);
    const fields = calls[0].body.customFields;
    assert.equal(fields.length, 3);
    assert.ok(!fields.some(field => field.id === 'SKg45GOfgzh35A9YFPXF'));
    assert.deepEqual(tagsOf(calls), ['website-lead']);
    assert.doesNotMatch(noteOf(calls), /I’d like to schedule/);
    assert.equal(fields[0].fieldValue, noteOf(calls));
  }
});

test('a repair lead skips blank optional answers', async () => {
  const {calls, fetcher} = ghl();
  assert.equal((await submitLead(repair(), {fetcher, env, now})).status, 200);
  assert.equal(calls[0].body.source, 'Website: Repair page');
  assert.deepEqual(tagsOf(calls), ['website-lead', 'website-repair-request']);
  assert.equal(noteOf(calls), 'John Crawford form submission: Website repair request\nSource: Website: Repair page\nName: Ada Lovelace\nPhone: +18185550142\nEmail: ada@example.com\nWhat’s broken: Cord snapped on a cellular shade.\nBought from: Costco\nZIP code: 91367\nService SMS opt-in: No\nPromotional SMS opt-in: No\nSMS consent captured 2026-11-25T17:30:00.000Z from /services/blind-shade-repair/\nPhotos selected: 0');
  assert.deepEqual(calls[0].body.customFields, [
    {id: 'INk19lHx5XU2HQQhdFNQ', fieldValue: noteOf(calls)},
    {id: 'OfVLHC3hwaE9autFcPpz', fieldValue: 'Cord snapped on a cellular shade.'},
    {id: 'mPeAbxuP1EXJ5FRkmD7K', fieldValue: 'Costco'},
  ]);
});

test('repair purchase dates stay date-only and invalid calendar dates never reach GHL', async () => {
  for (const value of ['2020', 'yesterday', '2023-02-29', '2024-02-30', '2024-13-01', '2024-2-9']) {
    const {calls, fetcher} = ghl();
    assert.equal((await submitLead(repair({'purchased-when': value}), {fetcher, env})).status, 400, value);
    assert.equal(calls.length, 0);
  }
  const {calls, fetcher} = ghl();
  assert.equal((await submitLead(repair({'purchased-when': '2024-02-29'}), {fetcher, env})).status, 200);
  assert.deepEqual(calls[0].body.customFields.find(field => field.id === 'RuaSSSqBjgysltRF496w'), {
    id: 'RuaSSSqBjgysltRF496w', fieldValue: '2024-02-29',
  });
  assert.match(noteOf(calls), /Bought: 2024-02-29\n/);
});

test('blank optional repair answers do not clear existing purchase fields', async () => {
  const {calls, fetcher} = ghl();
  assert.equal((await submitLead(repair({'purchased-when': '', 'purchased-from': ''}), {fetcher, env})).status, 200);
  assert.deepEqual(calls[0].body.customFields.map(field => field.id), ['INk19lHx5XU2HQQhdFNQ', 'OfVLHC3hwaE9autFcPpz']);
  assert.doesNotMatch(noteOf(calls), /Bought/);
});

test('a product-hub lead names its page and always writes the notification note', async () => {
  const {calls, fetcher} = ghl();
  const result = await submitLead({form: 'consultation', page: '/motorized-shades/', ...person}, {fetcher, env});
  assert.equal(result.status, 200);
  assert.equal(calls.length, 3);
  assert.match(noteOf(calls), /^John Crawford form submission: Website lead\nSource: Website: Motorized Shades page/);
  assert.equal(calls[0].body.source, 'Website: Motorized Shades page');
  assert.deepEqual(tagsOf(calls), ['website-lead']);
});

test('missing or invalid answers never reach GHL', async () => {
  const cases = [
    contact({product: ''}), contact({product: 'curtains'}), contact({'postal-code': '9136'}), contact({message: '  '}),
    contact({message: 'x'.repeat(3001)}), contact({'appointment-type': 'later'}), contact({form: 'quote'}),
    repair({problem: ''}), repair({'postal-code': undefined}), repair({'purchased-from': 'x'.repeat(161)}),
    repair({'purchased-when': ['2020']}), repair({website: 'https://spam.example'}), repair({elapsedMs: 10}),
    {form: 'consultation', page: '/shades/', ...person, email: 'ada@'},
  ];
  for (const data of cases) {
    const {calls, fetcher} = ghl();
    const result = await submitLead(data, {fetcher, env});
    assert.equal(result.status, 400, JSON.stringify(data));
    assert.equal(calls.length, 0);
  }
});

test('contact failures are reported and a failed notification note shows a warning', async () => {
  let {fetcher} = ghl({upsert: {status: 401, body: {}}});
  assert.equal((await submitLead(contact(), {fetcher, env})).status, 502);
  ({fetcher} = ghl({note: {status: 400}}));
  const saved = await submitLead(contact(), {fetcher, env});
  assert.equal(saved.status, 200);
  assert.match(saved.body.warning, /could not save the complete inquiry/);
  assert.equal((await submitLead(contact(), {fetcher, env: {GHL_LOCATION_ID: 'x'}})).status, 500);
});

test('the handler refuses other origins and the limiter caps each visitor', async () => {
  const handler = createLeadHandler(async () => ({status: 200, body: {success: true}}));
  const request = origin => new Request('https://www.example.com/api/lead', {method: 'POST', headers: {origin, 'content-type': 'application/json'}, body: '{}'});
  assert.equal((await handler(request('https://other.example'))).status, 403);
  assert.equal((await handler(request('https://www.example.com'))).status, 200);
  const limited = createRateLimiter({max: 2});
  assert.deepEqual([limited('ip', 0), limited('ip', 0), limited('ip', 0)], [false, false, true]);
});

test('every website form is live and matches what site.mjs expects', () => {
  const page = route => readFileSync(new URL(`../dist${route}index.html`, import.meta.url), 'utf8');
  const forms = [
    ...['/shades/', '/blinds/', '/shutters/', '/drapery/', '/motorized-shades/'].map(route => [route, 'consultation', []]),
    ['/contact/', 'contact', ['product', 'postal-code', 'appointment-type', 'message']],
    ['/services/blind-shade-repair/', 'repair', ['problem', 'purchased-when', 'purchased-from', 'postal-code', 'photos']],
  ];
  for (const [route, kind, names] of forms) {
    const form = page(route).match(new RegExp(`<form [^>]*data-lead-form="${kind}"[\\s\\S]*?</form>`))?.[0];
    assert.ok(form, `${route}: no ${kind} form`);
    assert.doesNotMatch(form.replace(/<input[^>]*type="file"[^>]*>|<button[^>]*type="submit"[^>]*>/g, ''), /\bdisabled\b/);
    // Off until app.js can handle the form; see the next test.
    assert.match(form, /<button[^>]*type="submit" disabled>/, `${route}: the send button must start off`);
    if (kind === 'repair') {
      assert.match(form, /type="file"[^>]*multiple[^>]*disabled/);
      for (const name of ['name', 'phone', 'email', 'postal-code', 'problem']) {
        const input = form.match(new RegExp(`<(?:input|textarea)\\b[^>]*name="${name}"[^>]*>`))?.[0];
        assert.ok(input && /\brequired\b/.test(input), `${route}: ${name} must be required`);
      }
      for (const name of ['purchased-when', 'purchased-from', 'photos']) {
        const input = form.match(new RegExp(`<input\\b[^>]*name="${name}"[^>]*>`))?.[0];
        assert.ok(input && !/\brequired\b/.test(input), `${route}: ${name} must remain optional`);
      }
      assert.match(form, /id="repair-purchased-when"[^>]*type="date"[^>]*aria-describedby="repair-date-help"/);
      assert.match(form, /id="repair-date-help"[^>]*>Purchase date is optional/);
    }
    for (const name of ['name', 'phone', 'email', 'website', ...names]) assert.match(form, new RegExp(`name="${name}"`), `${route}: ${name}`);
  }
  assert.doesNotMatch(page('/privacy/'), /do not accept submissions/);
});

test('app.js turns the send button on only once it handles the form', () => {
  // Sent any earlier, the browser reloads the page with the visitor's details in its address.
  const app = readFileSync(new URL('../dist/app.js', import.meta.url), 'utf8');
  const start = app.indexOf('const LEAD_MIN_FILL_MS');
  const setup = app.slice(start, app.indexOf('\n});\n', start) + 5);
  const button = {disabled: true, textContent: 'Request a consultation'};
  const handled = [];
  const form = {
    querySelector: selector => (selector.startsWith('button') ? button : {}),
    querySelectorAll: () => [],
    addEventListener: type => handled.push([type, button.disabled]),
  };
  vm.runInNewContext(setup, {document: {querySelectorAll: () => [form]}, humanCheck: () => ({})});
  assert.deepEqual(handled, [['submit', true]]);
  assert.equal(button.disabled, false);
});

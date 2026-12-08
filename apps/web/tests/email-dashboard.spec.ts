import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';

type Row = Record<string, any>;
const fixturePath = process.env.SCOUT_DASHBOARD_FIXTURES;
const fixtures: Row | null = fixturePath ? JSON.parse(readFileSync(fixturePath, 'utf8').replace(/^\uFEFF/, '')) : null;

async function signIn(page: Page) {
  const base = new URL(process.env.SCOUT_TEST_URL || 'http://localhost:3101');
  if (base.port === '3100') throw new Error('Dashboard browser mutations are forbidden on the production port.');
  await page.goto('/');
  await page.getByLabel('Username', { exact: true }).fill(process.env.SCOUT_TEST_USER!);
  await page.getByLabel('Password', { exact: true }).fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole('button', { name: 'Sign in →', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'A clearer view of your market.', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Emails', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Emails, with their evidence.', exact: true })).toBeVisible();
}

async function api(page: Page, path: string): Promise<Row> {
  const response = await page.request.get('/api/outreach' + path);
  expect(response.ok(), `Read-only dashboard API ${path}: ${response.status()}`).toBe(true);
  return response.json();
}

function contactsRegion(page: Page) { return page.getByRole('region', { name: 'Outreach contacts', exact: true }); }
function bulkRegion(page: Page) { return page.getByRole('form', { name: 'Bulk blacklist actions', exact: true }); }
function rows(page: Page) { return contactsRegion(page).locator('.email-desktop-table .email-contact-row'); }
function contactRow(page: Page, name: string) { return rows(page).filter({ hasText: name }).first(); }
async function view(page: Page, label: string, search = '') {
  const region = contactsRegion(page);
  await page.getByRole('button', { name: label, exact: true }).click();
  await region.getByLabel('Find contact', { exact: true }).fill(search);
  await expect(page.getByRole('button', { name: label, exact: true })).toHaveAttribute('aria-pressed', 'true');
}
async function openRow(page: Page, name: string) {
  const row = contactRow(page, name);
  await expect(row).toBeVisible();
  const action = row.getByRole('button', { name: 'Review & history', exact: true });
  if (await action.count()) await action.click();
  else await row.getByRole('button', { name, exact: true }).click();
  return page.getByRole('region', { name: 'Contact review', exact: true });
}
function watchSafety(page: Page) {
  const outbound: string[] = [], postRequests: string[] = [], pageErrors: string[] = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('request', request => {
    const url = new URL(request.url()), path = url.pathname;
    if (request.method() === 'POST' && path.startsWith('/api/outreach/')) postRequests.push(path);
    if (request.method() === 'POST' && /\/api\/outreach\/(?:campaigns\/[^/]+\/(?:enqueue|resume)|sender\/(?:resume|test|feedback-test)|test\/prepare)$/.test(path)) outbound.push(path);
    if (/(?:graph\.microsoft\.com|login\.microsoftonline\.com|outlook\.office365\.com)$/.test(url.hostname)) outbound.push(url.hostname + path);
  });
  return { outbound, postRequests, pageErrors };
}
async function unchangedLedger(page: Page, before: Row) {
  const after = await api(page, '/status');
  expect(after.counts).toEqual(before.counts);
  expect(after.paused).toBe(true);
  expect(after.emergency_stop).toBe(true);
  expect(after.outbound_delivery_enabled).toBe(false);
  expect(after.automatic_delivery_enabled).toBe(false);
  expect(after.mailbox_access_enabled).toBe(false);
  expect(after.mailbox_disconnected).toBe(true);
}

test.describe('fictional email-dashboard acceptance with delivery permanently locked', () => {
  test.skip(!fixtures, 'Requires the fresh isolated dashboard fixture runner; never seed production.');

  test('decision-maker tiers and profile relevance preserve published default and missing contacts', async ({ page }) => {
    const safety = watchSafety(page);
    await signIn(page);
    const before = await api(page, '/status');
    const region = contactsRegion(page);
    await expect(page.getByRole('button', { name: 'Published emails', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await region.getByLabel('Find contact', { exact: true }).fill('OFFLINE Dashboard Decision Marketing');
    await region.getByRole('combobox', { name: 'Decision-maker role', exact: true }).selectOption('department_leadership');
    await region.getByRole('combobox', { name: 'Business-profile relevance', exact: true }).selectOption('matched');
    await expect(rows(page)).toHaveCount(1);
    const martha = contactRow(page, 'Martha Muster');
    await expect(martha).toContainText('Head of Marketing');
    await expect(martha.locator('[data-priority="P2"]')).toContainText('head of marketing');
    await expect(martha).toContainText('Strong profile match');
    await expect(martha.getByRole('link', { name: 'Source evidence for Martha Muster', exact: true })).toHaveAttribute('href', /^https:\/\/decision-marketing\.example\.org\/team\//);
    await expect(martha).not.toContainText('info@');
    await region.getByRole('combobox', { name: 'Business-profile relevance', exact: true }).selectOption('not_relevant');
    await expect(rows(page)).toHaveCount(1);
    await expect(contactRow(page, 'Theo Technik')).toContainText('Outside profile');
    await view(page, 'Missing emails', 'OFFLINE Dashboard Decision Marketing');
    await region.getByRole('combobox', { name: 'Decision-maker role', exact: true }).selectOption('relevant_manager');
    await region.getByRole('combobox', { name: 'Business-profile relevance', exact: true }).selectOption('matched');
    await expect(rows(page)).toHaveCount(1);
    await expect(contactRow(page, 'Max Nordlicht')).toContainText('P3');
    await expect(contactRow(page, 'Max Nordlicht')).toContainText('No individual email');
    await expect(contactRow(page, 'Max Nordlicht')).toContainText('unknown');
    await view(page, 'All contacts', 'OFFLINE Dashboard Decision Marketing');
    await region.getByRole('combobox', { name: 'Decision-maker role', exact: true }).selectOption('decision_makers');
    await region.getByRole('combobox', { name: 'Business-profile relevance', exact: true }).selectOption('all');
    await region.getByRole('combobox', { name: 'Sort contacts', exact: true }).selectOption('relevance');
    await expect(rows(page)).toHaveCount(4);
    await expect(rows(page).first()).toContainText('Martha Muster');
    const columns = (await region.locator('thead th').allTextContents()).map(value => value.trim());
    expect(columns.indexOf('Generate')).toBe(columns.indexOf('E-Mail') + 1);
    const sourceRows = await api(page, '/contacts?view=all&q=OFFLINE%20Dashboard%20Decision%20Marketing&role_scope=decision_makers');
    expect(sourceRows.items.map((contact: Row) => contact.priority).sort()).toEqual(['P1', 'P2', 'P2', 'P3']);
    expect(sourceRows.items.find((contact: Row) => contact.name === 'Theo Technik').is_relevant_decision_maker).toBe(false);
    await unchangedLedger(page, before);
    expect(safety.outbound).toEqual([]);
    expect(safety.postRequests).toEqual([]);
    expect(safety.pageErrors).toEqual([]);
  });

  test('published default, all views, pagination, sorting and secondary addresses preserve provenance', async ({ page }) => {
    const safety = watchSafety(page);
    await signIn(page);
    const before = await api(page, '/status');
    const region = contactsRegion(page);
    await expect(page.getByRole('button', { name: 'Published emails', exact: true })).toHaveAttribute('aria-pressed', 'true');
    const published = await api(page, '/contacts?limit=100');
    expect(published.items.length).toBeGreaterThan(25);
    expect(published.items.every((person: Row) => person.published_individual && person.kind === 'individual_business' && person.generate === false)).toBe(true);
    for (const key of ['generated', 'missing', 'generic', 'review']) expect(published.items.some((person: Row) => person.id === fixtures!.contacts[key].id)).toBe(false);
    await region.getByLabel('Find contact', { exact: true }).fill('OFFLINE Dashboard Published');
    await region.getByRole('combobox', { name: 'Contacts per page', exact: true }).selectOption('25');
    await expect(rows(page)).toHaveCount(25);
    await region.getByRole('button', { name: /^Next(?: contacts| page| →)?$/i }).click();
    await expect(rows(page)).toHaveCount(2);
    await region.getByRole('combobox', { name: 'Sort contacts', exact: true }).selectOption('person');
    await region.getByRole('combobox', { name: 'Sort direction', exact: true }).selectOption('desc');
    await expect(rows(page).first()).toContainText('Ada Zulu');
    const columns = (await region.locator('thead th').allTextContents()).map(value => value.trim());
    const emailIndex = columns.findIndex(value => ['E-Mail', 'Email', 'Individual email'].includes(value));
    expect(emailIndex).toBeGreaterThan(-1);
    expect(columns.indexOf('Generate')).toBe(emailIndex + 1);
    await region.getByLabel('Find contact', { exact: true }).fill('Mila Multi');
    await expect(contactRow(page, 'Mila Multi')).toContainText(fixtures!.contacts.multi_address.published_email);
    await expect(contactRow(page, 'Mila Multi')).not.toContainText(fixtures!.contacts.multi_address.generic_email);
    const cases = [
      ['Generated suggestions', 'generated', 'Greta Generated'], ['Missing emails', 'missing', 'Mara Missing'],
      ['All contacts', 'all', 'Gina Generic'], ['New contacts', 'new', 'Ada Alpha'],
      ['Contacted — no reply', 'contacted', 'Anton Awaiting'], ['Replied', 'replied', 'Rene Replied'],
      ['Unsubscribed', 'unsubscribed', 'Una Unsubscribed'], ['3+ emails sent', 'company_limit', 'Selma Split'],
      ['Failed / invalid', 'failed', 'Inga Invalid'], ['Needs review', 'review', 'Rita Review'],
    ];
    for (const [label, code, name] of cases) {
      await view(page, label!, name!);
      await expect(contactRow(page, name!)).toBeVisible();
      const response = await api(page, '/contacts?view=' + code + '&q=' + encodeURIComponent(name!) + '&limit=100');
      expect(response.items.some((person: Row) => person.name === name)).toBe(true);
    }
    await view(page, 'Generated suggestions', 'Mila Multi');
    await expect(contactRow(page, 'Mila Multi')).toContainText(fixtures!.contacts.multi_address.generated_email);
    await expect(contactRow(page, 'Mila Multi')).toContainText('Generated — review');
    const secondary = (await api(page, '/contacts?view=generated&q=Mila%20Multi')).items[0];
    const openedSecondary = page.waitForResponse(response => {
      const url = new URL(response.url());
      return url.pathname === '/api/outreach/contacts/' + fixtures!.contacts.multi_address.id && url.searchParams.get('address_id') === secondary.address_id;
    });
    const detail = await openRow(page, 'Mila Multi');
    const openedContact = (await (await openedSecondary).json()).contact;
    expect(openedContact.generate).toBe(true);
    expect(openedContact.email_source_url).toBeFalsy();
    expect(openedContact.source_url).toBeFalsy();
    await expect(detail.getByRole('region', { name: 'Contact restrictions', exact: true })).toContainText('Generated — review');
    await detail.getByRole('button', { name: 'Close contact review', exact: true }).click();
    await view(page, 'All contacts', 'Gina Generic');
    await expect(contactRow(page, 'Gina Generic')).not.toContainText('bio@generic.example.org');
    const generic = await api(page, '/contacts/' + fixtures!.contacts.generic.id);
    expect(generic.contact.published_individual).toBe(false);
    expect(generic.contact.email).toBeFalsy();
    await view(page, 'Blacklisted', '');
    await expect(rows(page)).toHaveCount(0);
    await view(page, 'Published emails', 'Ada Alpha');
    await expect(contactRow(page, 'Ada Alpha')).toBeVisible();
    const failedContactPath = '**/api/outreach/contacts/' + fixtures!.contacts.published_01.id + '?**';
    await page.route(failedContactPath, route => route.fulfill({ status: 503, contentType: 'application/json',
      body: JSON.stringify({ detail: 'OFFLINE simulated contact details unavailable' }) }));
    await contactRow(page, 'Ada Alpha').getByRole('button', { name: 'Ada Alpha', exact: true }).click();
    await expect(page.getByRole('alert')).toContainText('OFFLINE simulated contact details unavailable');
    await expect(page.getByRole('dialog', { name: 'Contact details', exact: true })).toHaveCount(0);
    await page.unroute(failedContactPath);
    await page.getByRole('button', { name: 'Refresh outreach', exact: true }).click();
    await expect(page.getByRole('alert')).toHaveCount(0);
    await page.route('**/api/outreach/contacts?**', async route => {
      if (new URL(route.request().url()).searchParams.get('view') === 'generated') await route.fulfill({
        status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'OFFLINE simulated contacts request unavailable' }),
      });
      else await route.continue();
    });
    await view(page, 'Generated suggestions', 'Ada Alpha');
    await expect(page.getByRole('alert')).toContainText('OFFLINE simulated contacts request unavailable');
    await expect(rows(page)).toHaveCount(0);
    await page.unroute('**/api/outreach/contacts?**');
    await unchangedLedger(page, before);
    expect(safety.outbound).toEqual([]);
    expect(safety.pageErrors).toEqual([]);
  });

  test('individual, email, bulk and company blacklists persist without clearing unsubscribe or changing counts', async ({ page }) => {
    const safety = watchSafety(page);
    await signIn(page);
    const before = await api(page, '/status');
    const unaBefore = await api(page, '/contacts/' + fixtures!.contacts.overlap_una.id);
    await view(page, 'Published emails', 'Olga Open');
    let detail = await openRow(page, 'Olga Open');
    await detail.getByLabel('Contact blacklist reason', { exact: true }).fill('OFFLINE contact-only review');
    await detail.getByRole('button', { name: 'Blacklist contact', exact: true }).click();
    await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts.overlap_olga.id)).contact.blacklisted).toBe(true);
    await expect(detail).toContainText('OFFLINE contact-only review');
    await detail.getByRole('button', { name: 'Remove contact blacklist', exact: true }).click();
    await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts.overlap_olga.id)).contact.blacklisted).toBe(false);
    await detail.getByLabel('Contact blacklist reason', { exact: true }).fill('OFFLINE email-only review');
    await detail.getByRole('button', { name: 'Blacklist email', exact: true }).click();
    await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts.overlap_olga.id)).contact.blacklisted).toBe(true);
    await expect(detail.getByRole('button', { name: 'Remove email blacklist', exact: true })).toBeEnabled();
    let releaseReload!: () => void, reloadCaptured!: () => void;
    const heldReload = new Promise<void>((resolve) => { releaseReload = resolve; });
    const capturedReload = new Promise<void>((resolve) => { reloadCaptured = resolve; });
    let holdReload = true;
    const detailURL = '**/api/outreach/contacts/' + fixtures!.contacts.overlap_olga.id;
    await page.route(detailURL, async (route) => {
      if (route.request().method() !== 'GET' || !holdReload) { await route.continue(); return; }
      holdReload = false;
      const response = await route.fetch(); reloadCaptured();
      await heldReload;
      await route.fulfill({ response });
    });
    await detail.getByRole('button', { name: 'Remove email blacklist', exact: true }).click();
    await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts.overlap_olga.id)).contact.blacklisted).toBe(false);
    await capturedReload;
    await detail.getByRole('button', { name: 'Close contact review', exact: true }).click();
    await expect(page.getByRole('dialog', { name: 'Contact details', exact: true })).toHaveCount(0);
    releaseReload();
    await expect(page.getByRole('button', { name: 'Sync saved research contacts', exact: true })).toBeEnabled();
    await expect(page.getByRole('dialog', { name: 'Contact details', exact: true })).toHaveCount(0);
    await page.unroute(detailURL);
    await view(page, 'Published emails', fixtures!.companies.overlap.name);
    await expect(rows(page)).toHaveCount(2);
    const postsBeforeChecks = safety.postRequests.length;
    await bulkRegion(page).getByRole('combobox', { name: 'Blacklist scope', exact: true }).selectOption('company');
    await contactsRegion(page).getByRole('checkbox', { name: 'Select company ' + fixtures!.companies.overlap.name, exact: true }).check();
    await expect(page.getByRole('status', { name: 'Blacklist selection scope', exact: true })).toContainText('3 recorded contacts');
    expect(safety.postRequests.slice(postsBeforeChecks)).toEqual([]);
    await bulkRegion(page).getByLabel('Blacklist reason', { exact: true }).fill('OFFLINE company review includes hidden contacts');
    await bulkRegion(page).getByRole('button', { name: 'Blacklist selected', exact: true }).click();
    for (const key of ['overlap_olga', 'overlap_una', 'overlap_max']) {
      await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts[key].id)).contact.blacklisted).toBe(true);
    }
    const hiddenHistory = await api(page, '/contacts/' + fixtures!.contacts.overlap_max.id);
    expect(hiddenHistory.history.some((event: Row) => event.kind === 'manual_blacklist_added' && event.data.company_id === fixtures!.companies.overlap.id)).toBe(true);
    await page.getByRole('button', { name: 'Sync saved research contacts', exact: true }).click();
    await expect(page.getByRole('status', { name: 'Outreach action result', exact: true })).toContainText('Saved research contacts synced');
    expect((await api(page, '/contacts/' + fixtures!.contacts.overlap_max.id)).contact.blacklisted).toBe(true);
    await view(page, 'Blacklisted', fixtures!.companies.overlap.name);
    await bulkRegion(page).getByRole('combobox', { name: 'Blacklist scope', exact: true }).selectOption('company');
    await contactsRegion(page).getByRole('checkbox', { name: 'Select company ' + fixtures!.companies.overlap.name, exact: true }).check();
    await bulkRegion(page).getByRole('button', { name: 'Remove selected manual blacklists', exact: true }).click();
    await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts.overlap_olga.id)).contact.blacklisted).toBe(false);
    const unaAfter = await api(page, '/contacts/' + fixtures!.contacts.overlap_una.id);
    expect(unaAfter.contact.unsubscribed).toBe(true);
    expect(unaAfter.contact.do_not_contact).toBe(true);
    expect(unaAfter.contact.stopped_at).toBe(unaBefore.contact.stopped_at);
    expect(unaAfter.contact.sent_count).toBe(unaBefore.contact.sent_count);
    await view(page, 'Unsubscribed', 'Una Unsubscribed');
    detail = await openRow(page, 'Una Unsubscribed');
    await detail.getByLabel('Contact blacklist reason', { exact: true }).fill('OFFLINE manual overlay preserves opt-out');
    await detail.getByRole('button', { name: 'Blacklist contact', exact: true }).click();
    await expect(detail.getByRole('button', { name: 'Remove contact blacklist', exact: true })).toBeVisible();
    await detail.getByRole('button', { name: 'Remove contact blacklist', exact: true }).click();
    const finalUna = await api(page, '/contacts/' + fixtures!.contacts.overlap_una.id);
    expect(finalUna.contact.unsubscribed).toBe(true);
    expect(finalUna.contact.do_not_contact).toBe(true);
    expect(finalUna.contact.stopped_at).toBe(unaBefore.contact.stopped_at);
    await detail.getByRole('button', { name: 'Close contact review', exact: true }).click();
    await view(page, 'All contacts', fixtures!.companies.overlap.name);
    for (const key of ['overlap_olga', 'overlap_max']) await contactsRegion(page).getByRole('checkbox', { name: 'Select ' + fixtures!.contacts[key].person + ' for management', exact: true }).check();
    await bulkRegion(page).getByRole('combobox', { name: 'Blacklist scope', exact: true }).selectOption('email');
    await bulkRegion(page).getByLabel('Blacklist reason', { exact: true }).fill('OFFLINE invalid mixed email selection');
    const postsBeforeInvalidSelection = safety.postRequests.length;
    await bulkRegion(page).getByRole('button', { name: 'Blacklist selected', exact: true }).click();
    await expect(page.getByRole('alert')).toContainText(/(?:every|all|missing|no (?:individual )?email)/i);
    expect(safety.postRequests.slice(postsBeforeInvalidSelection)).toEqual([]);
    for (const key of ['overlap_olga', 'overlap_max']) {
      expect((await api(page, '/contacts/' + fixtures!.contacts[key].id)).contact.blacklisted).toBe(false);
      await contactsRegion(page).getByRole('checkbox', { name: 'Select ' + fixtures!.contacts[key].person + ' for management', exact: true }).uncheck();
    }
    await view(page, 'Published emails', 'OFFLINE Dashboard Published');
    await bulkRegion(page).getByRole('combobox', { name: 'Blacklist scope', exact: true }).selectOption('contact');
    for (const key of ['published_01', 'published_02']) await contactsRegion(page).getByRole('checkbox', { name: 'Select ' + fixtures!.contacts[key].person + ' for management', exact: true }).check();
    await bulkRegion(page).getByLabel('Blacklist reason', { exact: true }).fill('OFFLINE two-contact review');
    await bulkRegion(page).getByRole('button', { name: 'Blacklist selected', exact: true }).click();
    for (const key of ['published_01', 'published_02']) await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts[key].id)).contact.blacklisted).toBe(true);
    expect((await api(page, '/contacts/' + fixtures!.contacts.published_03.id)).contact.blacklisted).toBe(false);
    await view(page, 'Blacklisted', 'OFFLINE Dashboard Published');
    for (const key of ['published_01', 'published_02']) await contactsRegion(page).getByRole('checkbox', { name: 'Select ' + fixtures!.contacts[key].person + ' for management', exact: true }).check();
    await bulkRegion(page).getByRole('button', { name: 'Remove selected manual blacklists', exact: true }).click();
    for (const key of ['published_01', 'published_02']) await expect.poll(async () => (await api(page, '/contacts/' + fixtures!.contacts[key].id)).contact.blacklisted).toBe(false);
    await unchangedLedger(page, before);
    expect(safety.outbound).toEqual([]);
    expect(safety.pageErrors).toEqual([]);
  });

  test('details distinguish company, contact and test history; future office-hour edits cannot unlock sending', async ({ page }) => {
    const safety = watchSafety(page);
    await signIn(page);
    const before = await api(page, '/status');
    await view(page, '3+ emails sent', 'Selma Split');
    let detail = await openRow(page, 'Selma Split');
    await expect(detail.locator('dl[aria-label="Contact message counts"]')).toContainText('1');
    await expect(detail.locator('dl[aria-label="Company message counts"]')).toContainText('3');
    const split = (await api(page, '/contacts/' + fixtures!.contacts.company_split_selma.id)).contact;
    expect(split.production_sent_count).toBe(1);
    expect(split.company_production_sent_count).toBe(3);
    expect(split.sent_count).toBe(1);
    await expect(detail).toContainText('Mailbox disconnected');
    await detail.getByRole('button', { name: 'Close contact review', exact: true }).click();
    await view(page, 'All contacts', 'Tessa Testhistory');
    detail = await openRow(page, 'Tessa Testhistory');
    const testOnly = (await api(page, '/contacts/' + fixtures!.contacts.test_only.id)).contact;
    expect(testOnly.production_sent_count).toBe(0);
    expect(testOnly.test_sent_count).toBe(3);
    expect(testOnly.sent_count).toBe(3);
    const newProspects = await api(page, '/contacts?view=new&q=Tessa%20Testhistory');
    expect(newProspects.items).toHaveLength(0);
    await expect(detail.locator('dl[aria-label="Contact message counts"]')).toContainText('test');
    await expect(detail.locator('dl[aria-label="Contact message counts"]')).toContainText('3');
    const limit = await api(page, '/contacts?view=company_limit&q=Tessa%20Testhistory');
    expect(limit.items).toHaveLength(0);
    await page.screenshot({ path: 'test-results/email-dashboard-contact-details.png', fullPage: true });
    await detail.getByRole('button', { name: 'Close contact review', exact: true }).click();
    await page.getByRole('tab', { name: 'Sender settings', exact: true }).click();
    const sender = page.getByRole('region', { name: 'Sender settings', exact: true });
    const office = page.getByRole('form', { name: 'Future office hours', exact: true });
    await expect(office.getByLabel('Office hours start', { exact: true })).toHaveValue('09:00');
    await expect(office.getByLabel('Office hours end', { exact: true })).toHaveValue('17:00');
    await office.getByLabel('Office hours end', { exact: true }).fill('16:30');
    await office.getByRole('button', { name: 'Save future office hours', exact: true }).click();
    await expect.poll(async () => (await api(page, '/office-hours')).end).toBe('16:30');
    for (const label of ['Test connection (no message)', 'Check feedback connection', 'Resume sender']) await expect(sender.getByRole('button', { name: label, exact: true })).toBeDisabled();
    await expect(sender.getByRole('button', { name: 'Save sender settings', exact: true })).toHaveCount(0);
    await expect(sender.getByLabel('From mailbox', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('status', { name: 'Mailbox delivery status', exact: true })).toContainText('Mailbox disconnected — Sending disabled');
    await page.reload();
    await page.getByRole('button', { name: 'Emails', exact: true }).click();
    await page.getByRole('tab', { name: 'Sender settings', exact: true }).click();
    await expect(page.getByRole('form', { name: 'Future office hours', exact: true }).getByLabel('Office hours end', { exact: true })).toHaveValue('16:30');
    await unchangedLedger(page, before);
    expect(safety.outbound).toEqual([]);
    expect(safety.pageErrors).toEqual([]);
  });

  test('compact desktop rows and mobile cards remain readable without page overflow', async ({ page }) => {
    const safety = watchSafety(page);
    await page.setViewportSize({ width: 1440, height: 1000 });
    await signIn(page);
    const before = await api(page, '/status');
    const filteredResponse = page.waitForResponse(response => {
      const url = new URL(response.url());
      return url.pathname === '/api/outreach/contacts' && url.searchParams.get('view') === 'published'
        && url.searchParams.get('q') === 'OFFLINE Dashboard Published';
    });
    await view(page, 'Published emails', 'OFFLINE Dashboard Published');
    await filteredResponse;
    await expect(contactsRegion(page).locator('.email-desktop-table')).toHaveAttribute('aria-busy', 'false');
    await expect(rows(page)).toHaveCount(25);
    await expect(rows(page).first()).toContainText('Ada Alpha');
    const heights = await rows(page).evaluateAll(elements => elements.map(element => element.getBoundingClientRect().height));
    expect(heights.every(height => height >= 48 && height <= 66), 'Desktop contact rows should remain about 48–64px high.').toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({ path: 'test-results/email-dashboard-desktop.png', fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    await view(page, 'Generated suggestions', 'Greta Generated');
    const card = contactsRegion(page).locator('.email-mobile-card').filter({ hasText: 'Greta Generated' }).first();
    await expect(card).toBeVisible();
    await expect(card).toContainText('greta@generated.example.org');
    await expect(card).toContainText('Generated');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({ path: 'test-results/email-dashboard-mobile.png', fullPage: true });
    await unchangedLedger(page, before);
    expect(safety.postRequests).toEqual([]);
    expect(safety.outbound).toEqual([]);
    expect(safety.pageErrors).toEqual([]);
  });
});

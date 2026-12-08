import { test, expect, type Page } from '@playwright/test';

async function signIn(page: Page) {
  const base = new URL(process.env.SCOUT_TEST_URL || 'http://localhost:3101');
  if (base.port === '3100') throw new Error('Outreach browser mutations require the isolated test stack, never production port 3100.');
  await page.goto('/');
  await page.getByLabel('Username', { exact: true }).fill(process.env.SCOUT_TEST_USER!);
  await page.getByLabel('Password', { exact: true }).fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole('button', { name: 'Sign in →' }).click();
  await expect(page.getByRole('heading', { name: 'A clearer view of your market.', exact: true })).toBeVisible();
}

async function api(page: Page, path: string, body?: unknown) {
  const me = await (await page.request.get('/api/auth/me')).json();
  const response = body === undefined ? await page.request.get('/api/outreach' + path)
    : await page.request.post('/api/outreach' + path, { data: body, headers: { 'x-csrf-token': me.csrf } });
  expect(response.ok(), `Outreach API ${path} returned ${response.status()}`).toBe(true);
  return response.json();
}

test('outreach preserves provenance, source evidence and reviewed drafts without sending to a prospect', async ({ page }) => {
  const errors: string[] = [];
  const deliveryActions: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname;
    if (request.method() === 'POST' && /\/api\/outreach\/(?:campaigns\/[^/]+\/(?:enqueue|resume)|sender\/(?:resume|test|feedback-test)|test\/prepare)$/.test(path)) deliveryActions.push(path);
  });
  await signIn(page);
  await page.getByRole('button', { name: 'Custom bounds', exact: true }).click();
  await page.getByLabel('Run name').fill('OFFLINE TEST executive contacts · outreach browser');
  await page.getByLabel('IT consulting', { exact: true }).check();
  await page.getByLabel('Maximum candidates', { exact: true }).fill('1');
  await page.getByLabel('Target qualifying companies').fill('1');
  await page.getByLabel('Maximum websites attempted').fill('1');
  await page.getByLabel('Pages per website').fill('3');
  await page.getByRole('button', { name: 'Start research' }).click();
  await expect(page.getByRole('heading', { name: 'Test Nordstern GmbH', exact: true })).toBeVisible({ timeout: 90000 });
  await page.getByRole('button', { name: 'Emails', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Emails, with their evidence.', exact: true })).toBeVisible();
  const deliveryStatus = page.getByRole('status', { name: 'Mailbox delivery status', exact: true });
  await expect(deliveryStatus).toContainText('Mailbox disconnected — Sending disabled');
  await expect(page.getByRole('button', { name: 'Sync saved research contacts', exact: true })).toBeEnabled();
  await page.getByRole('button', { name: 'Sync saved research contacts', exact: true }).click();
  await expect(page.getByRole('status', { name: 'Outreach action result', exact: true })).toContainText('Saved research contacts synced');
  const contacts = page.getByRole('region', { name: 'Outreach contacts', exact: true });
  await contacts.getByLabel('Find contact', { exact: true }).fill('anna@fixture.example.org');
  await contacts.getByText('Additional filters', { exact: true }).click();
  await contacts.getByRole('combobox', { name: 'Email origin', exact: true }).selectOption('published');
  const row = contacts.locator('.email-contact-row').filter({ has: page.getByRole('button', { name: 'Anna Beispiel', exact: true }) }).first();
  await expect(row).toBeVisible();
  const columns = (await contacts.locator('thead th').allTextContents()).map(value => value.trim());
  const emailColumn = columns.findIndex(value => ['E-Mail', 'Email', 'Individual email'].includes(value));
  expect(emailColumn).toBeGreaterThan(-1);
  expect(columns.indexOf('Generate')).toBe(emailColumn + 1);
  await expect(row).toContainText('anna@fixture.example.org');
  await expect(row.locator('td').nth(columns.indexOf('Generate'))).toHaveText('false');
  await row.getByRole('button', { name: 'Anna Beispiel', exact: true }).click();
  const review = page.getByRole('region', { name: 'Contact review', exact: true });
  await expect(review.getByRole('region', { name: 'Contact restrictions', exact: true }).getByRole('link', { name: 'Email source', exact: false })).toHaveAttribute('href', 'https://fixture.example.org/team/');
  await expect(review.locator('dl[aria-label="Contact message counts"]')).toContainText('0');
  await review.getByLabel('Role-check reference', { exact: true }).fill('https://fixture.example.org/team/');
  await review.getByLabel('Role-check notes', { exact: true }).fill('OFFLINE TEST: exact fictional leadership card inspected; no external profile fetch.');
  await review.getByRole('button', { name: 'Record manual role check', exact: true }).click();
  await expect(review.getByRole('status')).toContainText('Manual role check recorded');
  await expect(review).toContainText('manual role check');
  await review.getByRole('button', { name: 'Close contact review', exact: true }).click();
  await row.getByRole('checkbox', { name: 'Select Anna Beispiel for management', exact: true }).check();
  await page.getByRole('button', { name: 'Draft for 1 selected contacts', exact: true }).click();
  await page.getByLabel('Campaign name', { exact: true }).fill('OFFLINE TEST — excluded fictional prospect');
  await page.getByLabel('Initial subject', { exact: true }).fill('OFFLINE TEST preview only');
  await page.getByLabel('Initial message text', { exact: true }).fill('Fictional fixture message for rendered preview. This must not be sent.');
  await page.getByRole('button', { name: 'Save campaign draft', exact: true }).click();
  await expect(page.getByRole('status', { name: 'Outreach action result', exact: true })).toContainText('Draft saved. No messages were queued.');
  await expect(page.getByRole('button', { name: 'Prepare recipient and message preview', exact: true })).toBeEnabled();
  await expect(page.getByRole('button', { name: 'Resume campaign', exact: true })).toBeDisabled();
  await page.getByRole('button', { name: 'Prepare recipient and message preview', exact: true }).click();
  const preview = page.getByRole('region', { name: 'Campaign recipient preview', exact: true });
  await expect(preview).toContainText('Excluded from sending');
  await expect(preview).toContainText('Outside the authorized self-test pair');
  await expect(preview).toContainText('Unsubscribe / Stop sending offers:');
  await preview.getByRole('checkbox', { name: 'I reviewed the recipients, content and recorded sending basis.', exact: true }).check();
  await expect(preview.getByRole('button', { name: 'Queue 0 reviewed messages for sending', exact: true })).toBeDisabled();
  await expect(deliveryStatus).toContainText('Mailbox disconnected — Sending disabled');
  await page.getByRole('tab', { name: 'Sender settings', exact: true }).click();
  const sender = page.getByRole('region', { name: 'Sender settings', exact: true });
  await expect(sender).toContainText('Display only. No control on this page can reconnect the mailbox or activate delivery.');
  await expect(sender.locator('input[type="password"]')).toHaveCount(0);
  await expect(sender.getByRole('button', { name: 'Test connection (no message)', exact: true })).toBeDisabled();
  await expect(sender.getByRole('button', { name: 'Check feedback connection', exact: true })).toBeDisabled();
  await expect(sender.getByRole('button', { name: 'Resume sender', exact: true })).toBeDisabled();
  await expect(sender.getByRole('button', { name: 'Save sender settings', exact: true })).toHaveCount(0);
  await expect(sender.getByLabel('From mailbox', { exact: true })).toHaveCount(0);
  await sender.getByText('Saved non-secret mailbox settings', { exact: true }).click();
  await expect(sender.locator('.email-saved-settings')).toContainText('b.sherifi@digitaldiamonds.agency');
  await expect(page.getByRole('button', { name: 'Prepare authorized self-test (draft only)', exact: true })).toBeDisabled();
  await expect(deliveryStatus).toContainText('Mailbox disconnected — Sending disabled');
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: 'test-results/outreach-mobile.png', fullPage: true });
  expect(deliveryActions).toEqual([]);
  expect(errors).toEqual([]);
});

test('unsubscribe Cancel changes nothing and closes safely; Confirm stops a below-cap contact without login', async ({ page, browser }) => {
  await signIn(page);
  const prepared = await api(page, '/test/prepare', {});
  const detail = await api(page, '/contacts/' + prepared.contact.id);
  expect(detail.contact.origin).toBe('user_provided');
  expect(detail.contact.generate).toBeNull();
  expect(detail.contact.sent_count).toBeLessThan(3);
  expect(detail.contact.do_not_contact, 'Use a fresh isolated browser database; never clear a durable opt-out for a rerun.').toBe(false);
  const preview = await api(page, '/campaigns/' + prepared.campaign.id + '/preview', {});
  const unsubscribe = preview.items[0].unsubscribe_url;
  expect(unsubscribe).toBeTruthy();
  expect(unsubscribe).not.toContain('@');
  const popupContext = await browser.newContext();
  try {
    const opener = await popupContext.newPage();
    await opener.goto('about:blank');
    const opened = opener.waitForEvent('popup');
    await opener.evaluate((url) => { window.open(url, '_blank'); }, unsubscribe);
    const popup = await opened;
    await expect(popup.getByRole('heading', { name: 'Stop receiving offers from us?', exact: true })).toBeVisible();
    await expect(popup.getByRole('button', { name: 'Confirm', exact: true })).toBeVisible();
    const closed = popup.waitForEvent('close');
    await popup.getByRole('button', { name: 'Cancel', exact: true }).click();
    await closed;
    const afterClose = await api(page, '/contacts/' + prepared.contact.id);
    expect(afterClose.contact.do_not_contact).toBe(false);
    expect(afterClose.contact.sent_count).toBe(detail.contact.sent_count);
  } finally { await popupContext.close(); }
  const context = await browser.newContext();
  // Deterministically exercise the browser-refused-close fallback; the real
  // script-opened-tab closure above exercises window.close without a stub.
  await context.addInitScript(() => { window.close = () => {}; });
  const publicPage = await context.newPage();
  const requests: Array<{ path: string; method: string }> = [];
  publicPage.on('request', (request) => { const path = new URL(request.url()).pathname; if (path.startsWith('/api/')) requests.push({ path, method: request.method() }); });
  try {
    await publicPage.goto(unsubscribe);
    await expect(publicPage.getByRole('region', { name: 'Unsubscribe from offers', exact: true })).toBeVisible();
    const afterGet = await api(page, '/contacts/' + prepared.contact.id);
    expect(afterGet.contact.do_not_contact).toBe(false);
    expect(afterGet.contact.sent_count).toBe(detail.contact.sent_count);
    await expect(publicPage.getByRole('heading', { name: 'Stop receiving offers from us?', exact: true })).toBeVisible();
    await publicPage.getByRole('button', { name: 'Cancel', exact: true }).click();
    await expect(publicPage.getByRole('heading', { name: 'Unsubscribe cancelled.', exact: true })).toBeFocused();
    await expect(publicPage.getByRole('status')).toHaveText('Your preferences have not changed. You can close this tab.');
    await expect(publicPage.getByRole('button', { name: 'Confirm', exact: true })).toHaveCount(0);
    expect(requests.filter((request) => request.method === 'POST')).toEqual([]);
    const afterCancel = await api(page, '/contacts/' + prepared.contact.id);
    expect(afterCancel.contact.do_not_contact).toBe(false);
    expect(afterCancel.contact.sent_count).toBe(detail.contact.sent_count);
    await publicPage.setViewportSize({ width: 390, height: 844 });
    expect(await publicPage.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await publicPage.screenshot({ path: 'test-results/unsubscribe-cancel-mobile.png', fullPage: true });
    await publicPage.reload();
    await publicPage.getByRole('button', { name: 'Confirm', exact: true }).click();
    await expect(publicPage.getByRole('heading', { name: 'You’re unsubscribed.', exact: true })).toBeVisible();
    expect(requests.filter((request) => request.method === 'POST')).toHaveLength(1);
    expect(requests.some((request) => /\/auth\/|\/runs|\/outreach\/contacts/.test(request.path))).toBe(false);
    await expect(publicPage.getByLabel('Username', { exact: true })).toHaveCount(0);
    const afterPost = await api(page, '/contacts/' + prepared.contact.id);
    expect(afterPost.contact.do_not_contact).toBe(true);
    expect(afterPost.contact.reason_code).toBe('unsubscribed');
    expect(afterPost.contact.sent_count).toBe(detail.contact.sent_count);
    await publicPage.reload();
    await expect(publicPage.getByRole('heading', { name: 'You’re unsubscribed.', exact: true })).toBeVisible();
    const token = new URL(unsubscribe).pathname.split('/').at(-1)!;
    const repeat = await context.request.post(new URL('/api/outreach/unsubscribe/' + encodeURIComponent(token), unsubscribe).href, { data: {} });
    expect(repeat.ok()).toBe(true);
    expect((await api(page, '/contacts/' + prepared.contact.id)).contact.sent_count).toBe(detail.contact.sent_count);
  } finally { await context.close(); }
});

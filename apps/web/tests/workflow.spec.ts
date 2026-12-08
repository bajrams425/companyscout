import { test, expect } from "@playwright/test";
test("login, filters, queued research, evidence, manual audit and XLSX", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page
    .getByLabel("Username", { exact: true })
    .fill(process.env.SCOUT_TEST_USER || "browser-test");
  await page
    .getByLabel("Password", { exact: true })
    .fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole("button", { name: "Sign in →" }).click();
  await expect(
    page.getByRole("heading", { name: "A clearer view of your market." }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Custom bounds", exact: true })
    .click();
  await page.getByLabel("Run name").fill("OFFLINE TEST browser workflow");
  await page.getByLabel("IT consulting", { exact: true }).check();
  await page.getByRole('combobox', { name: 'Discovery source', exact: true }).selectOption('osm');
  await expect(page.getByText('OpenStreetMap uses locally imported Geofabrik extracts.', { exact: false })).toBeVisible();
  await page.getByRole('combobox', { name: 'Discovery source', exact: true }).selectOption('both');
  await expect(page.getByRole('combobox', { name: 'Discovery source', exact: true })).toHaveValue('both');
  await page.getByRole('combobox', { name: 'Discovery source', exact: true }).selectOption('overture');
  await page.getByLabel("Maximum candidates", { exact: true }).fill("10");
  await page.getByLabel("Target qualifying companies").fill("10");
  await page.getByLabel("Pages per website").fill("3");
  await page.getByLabel("Maximum websites attempted").fill("5");
  await page.getByRole("button", { name: "Start research" }).click();
  await expect(
    page.getByRole("heading", {
      name: "OFFLINE TEST browser workflow",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByText("Research is underway.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", {
      name: "Test Nordstern GmbH & Co. KG",
      exact: true,
    }),
  ).toBeVisible({ timeout: 90000 });
  const availability=page.getByRole('region',{name:'Contact availability and completeness'});
  await expect(availability).toContainText('1 with usable published contact information');
  await expect(availability).toContainText('Published management email');
  await expect(availability).toContainText('Published owner-specific email');
  await expect(page.getByLabel('Assessment coverage')).toContainText('Deferred candidates have no company-validation verdict');
  await availability.getByText('Extraction completeness — qualified companies only',{exact:true}).click();
  await expect(availability.getByRole('table')).toContainText('100%');
  await expect(page.getByText('Discovery: Overture',{exact:true})).toBeVisible();
  const leadership=page.getByRole('region',{name:'Decision-Maker availability',exact:true});
  await expect(leadership).toContainText('Companies with an attributed individual work email');
  const totalPeople=leadership.locator('.decision-maker-metrics > div').filter({hasText:'Named decision-makers'});
  await expect(totalPeople.locator('strong')).toHaveText('2');
  await expect(page.getByRole('button',{name:'Download all qualifying results (.xlsx)'})).toBeEnabled({timeout:30000});
  const contactFilter=page.getByRole('combobox',{name:'Contact coverage',exact:true});
  await contactFilter.selectOption('attributed_email');
  await expect(page.getByRole('heading',{name:'No records match this contact filter.',exact:true})).toBeVisible();
  await contactFilter.selectOption('ceo_director');
  await expect(page.getByRole('heading',{name:'Test Nordstern GmbH & Co. KG',exact:true})).toBeVisible();
  await contactFilter.selectOption('senior_management');
  await expect(page.getByRole('heading',{name:'No records match this contact filter.',exact:true})).toBeVisible();
  await expect(page.getByText('No preview records',{exact:true})).toBeVisible();
  await contactFilter.selectOption('all');
  await page
    .getByRole("heading", { name: "Test Nordstern GmbH & Co. KG", exact: true })
    .click();
  await page.getByRole('button',{name:'Decision-Makers',exact:true}).click();
  const people=page.getByRole('region',{name:'Named decision-makers',exact:true});
  await expect(people.locator('.decision-maker-card')).toHaveCount(2);
  const anna=people.locator('.decision-maker-card').filter({has:page.getByRole('heading',{name:'Anna Beispiel',exact:true})});
  const bert=people.locator('.decision-maker-card').filter({has:page.getByRole('heading',{name:'Bert Muster',exact:true})});
  await expect(anna.locator('dt:has-text("Role category / priority") + dd')).toContainText('Unknown');
  await expect(anna).toContainText('Geschäftsführer');
  await expect(anna.getByText('Needs verification',{exact:true})).toBeVisible();
  await expect(anna.locator('dt:has-text("Individual work email") + dd')).toHaveText('Attribution needs verification');
  await expect(anna.locator('dt:has-text("Individual work email") + dd')).not.toContainText('anna@fixture.example.org');
  await expect(anna.getByRole('link',{name:'Person source',exact:false})).toHaveAttribute('href','https://fixture.example.org/impressum');
  await expect(bert.locator('dt:has-text("Individual work email") + dd')).toHaveText('Not found');
  await expect(bert.locator('dt:has-text("Individual work email") + dd')).not.toContainText('anna@fixture.example.org');
  await expect(bert.locator('dt:has-text("Individual work email") + dd')).not.toContainText('info@fixture.example.org');
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:'test-results/decision-makers-mobile.png',fullPage:true});
  await page.setViewportSize({width:1280,height:900});
  await page.getByRole('button',{name:'Company & contacts',exact:true}).click();
  await expect(page.getByRole('dialog')).toContainText('info@fixture.example.org');
  await page
    .getByRole("button", { name: "Sources & evidence", exact: true })
    .click();
  await expect(page.getByRole("blockquote").first()).toBeVisible();
  await page
    .getByRole("button", { name: "Manual registry check", exact: true })
    .click();
  await page
    .getByLabel("Official source URL or document reference")
    .fill("OFFLINE TEST document 123");
  const auditNote = "Fixture identity checked for browser verification only. " + Date.now();
  await page
    .getByLabel("What did you check?")
    .fill(auditNote);
  await page.getByRole("button", { name: "Record manual check" }).click();
  await expect(
    page.getByText(auditNote),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close company detail" }).click();
  const pending = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "Download all qualifying results (.xlsx)" })
    .click();
  const download = await pending;
  expect(download.suggestedFilename()).toMatch(/\.xlsx$/);
  const path = await download.path();
  const fs = await import("node:fs");
  expect(fs.readFileSync(path!).subarray(0, 2).toString()).toBe("PK");
  await page.evaluate(() => scrollTo(0, 0));
  await page.screenshot({
    path: "test-results/research-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: "test-results/research-mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
});

test("specific reasons are visible for a real CSV run with no website", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Username", { exact: true }).fill(process.env.SCOUT_TEST_USER!);
  await page.getByLabel("Password", { exact: true }).fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole("button", { name: "Sign in →" }).click();
  await page.getByRole("button", { name: "Custom bounds", exact: true }).click();
  await page.getByLabel("Run name").fill("OFFLINE TEST specific review reasons");
  await page.getByLabel("IT consulting", { exact: true }).check();
  await page.getByLabel("Maximum candidates", { exact: true }).fill("1");
  await page.getByLabel("Target qualifying companies").fill("1");
  await page.getByLabel("Discovery source").selectOption("csv");
  await page.getByText("Authorised CSV import details", { exact: true }).click();
  await page.getByLabel("CSV content").fill("name,website\nOFFLINE TEST Review Fixture,\n");
  await page.getByRole("button", { name: "Start research" }).click();
  await expect(page.getByRole("heading", { name: "OFFLINE TEST specific review reasons", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Needs review", exact: true }).click();
  await expect(page.getByText("No website URL supplied by the discovery source.", { exact: true })).toBeVisible({ timeout: 30000 });
  await expect(page.getByText('Not assessed — no website available', { exact: true })).toBeVisible();
  await expect(page.getByText("No Impressum/legal notice fetched within the crawl limits.", { exact: true })).toHaveCount(0);
  await page.getByText('Candidate discovery and crawl decisions', { exact: true }).click();
  await page.getByRole('button', { name: 'Load candidate decisions', exact: true }).click();
  await expect(page.getByRole('cell', { name: 'No website supplied', exact: true })).toBeVisible();
  await expect(page.getByRole('cell', { name: 'missing website', exact: false })).toBeVisible();
  await page.getByRole("heading", { name: "OFFLINE TEST Review Fixture", exact: true }).click();
  await expect(page.getByRole("dialog").getByLabel("Classification reasons")).toContainText("No website URL supplied");
});

test('published individual work email stays with its named director and filters only the preview', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Username',{exact:true}).fill(process.env.SCOUT_TEST_USER!);
  await page.getByLabel('Password',{exact:true}).fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole('button',{name:'Sign in →'}).click();
  await page.getByRole('button',{name:'Custom bounds',exact:true}).click();
  await page.getByLabel('Run name').fill('OFFLINE TEST executive contacts');
  await page.getByLabel('IT consulting',{exact:true}).check();
  await page.getByLabel('Maximum candidates',{exact:true}).fill('1');
  await page.getByLabel('Target qualifying companies').fill('1');
  await page.getByLabel('Maximum websites attempted').fill('1');
  await page.getByLabel('Pages per website').fill('3');
  await page.getByRole('button',{name:'Start research'}).click();
  await expect(page.getByRole('heading',{name:'Test Nordstern GmbH',exact:true})).toBeVisible({timeout:90000});
  await expect(page.getByRole('button',{name:'Download all qualifying results (.xlsx)'})).toBeEnabled({timeout:30000});
  const leadership=page.getByRole('region',{name:'Decision-Maker availability',exact:true});
  await expect(leadership.locator('.decision-maker-metrics > div').filter({hasText:'Companies with an attributed individual work email'}).locator('strong')).toHaveText('1');
  const filter=page.getByRole('combobox',{name:'Contact coverage',exact:true});
  await filter.selectOption('attributed_email');
  await expect(page.getByRole('heading',{name:'Test Nordstern GmbH',exact:true})).toBeVisible();
  await filter.selectOption('ceo_director');
  await expect(page.getByRole('heading',{name:'Test Nordstern GmbH',exact:true})).toBeVisible();
  await filter.selectOption('senior_management');
  await expect(page.getByRole('heading',{name:'No records match this contact filter.',exact:true})).toBeVisible();
  await expect(leadership.locator('.decision-maker-metrics > div').filter({hasText:'Named decision-makers'}).locator('strong')).toHaveText('2');
  await filter.selectOption('all');
  await page.getByRole('heading',{name:'Test Nordstern GmbH',exact:true}).click();
  await page.getByRole('button',{name:'Decision-Makers',exact:true}).click();
  const people=page.getByRole('region',{name:'Named decision-makers',exact:true});
  const anna=people.locator('.decision-maker-card').filter({has:page.getByRole('heading',{name:'Anna Beispiel',exact:true})});
  const bert=people.locator('.decision-maker-card').filter({has:page.getByRole('heading',{name:'Bert Muster',exact:true})});
  await expect(people.locator('.decision-maker-card')).toHaveCount(2);
  await expect(anna.locator('dt:has-text("Role category / priority") + dd')).toContainText('P1');
  await expect(anna.locator('dt:has-text("Normalized role") + dd')).toContainText('managing director');
  await expect(anna.getByText('Publicly attributed individual work email',{exact:true})).toBeVisible();
  await expect(anna.locator('dt:has-text("Individual work email") + dd')).toContainText('anna@fixture.example.org');
  await expect(anna.getByRole('link',{name:'Email source',exact:false})).toHaveAttribute('href','https://fixture.example.org/team/');
  await expect(anna.locator('dt:has-text("Individual telephone") + dd')).toContainText('+4930123456');
  await expect(anna.locator('dt:has-text("Individual telephone") + dd').getByRole('button',{name:'Suppress telephone',exact:true})).toBeVisible();
  await expect(anna.getByRole('link',{name:'Telephone source',exact:false})).toHaveAttribute('href','https://fixture.example.org/team/');
  await expect(bert.locator('dt:has-text("Individual work email") + dd')).toHaveText('Not found');
  await expect(bert.locator('dt:has-text("Individual work email") + dd')).not.toContainText('anna@fixture.example.org');
  await expect(bert.locator('dt:has-text("Individual work email") + dd')).not.toContainText('info@fixture.example.org');
  await expect(bert.locator('dt:has-text("Individual telephone") + dd')).toHaveText('Not found');
  await page.getByRole('button',{name:'Company & contacts',exact:true}).click();
  const companyContacts=page.getByRole('region',{name:'Company contacts',exact:true});
  await expect(companyContacts).toContainText('info@fixture.example.org');
  await expect(companyContacts).toContainText('+4930123450');
  await expect(companyContacts).not.toContainText('+4930123456');
  await expect(companyContacts).not.toContainText('anna@fixture.example.org');
  const unconfirmed=page.getByRole('region',{name:'Other published contacts (attribution unconfirmed)',exact:true});
  await expect(unconfirmed).toContainText('published-only@fixture.example.org');
  await expect(unconfirmed).not.toContainText('anna@fixture.example.org');
  await expect(unconfirmed).not.toContainText('+4930123456');
  await page.getByRole('button',{name:'Close company detail'}).click();
  await filter.selectOption('senior_management');
  const pending=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download all qualifying results (.xlsx)'}).click();
  expect((await pending).suggestedFilename()).toMatch(/\.xlsx$/);
});

test('completed discovery continues saved candidates without classifying budget skips as reviews', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Username', {exact:true}).fill(process.env.SCOUT_TEST_USER!);
  await page.getByLabel('Password', {exact:true}).fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole('button', {name:'Sign in →'}).click();
  await page.getByRole('button', {name:'Custom bounds',exact:true}).click();
  await page.getByLabel('Run name').fill('OFFLINE TEST continuation workflow');
  await page.getByLabel('IT consulting',{exact:true}).check();
  await page.getByLabel('Maximum candidates',{exact:true}).fill('3');
  await page.getByLabel('Target qualifying companies').fill('3');
  await page.getByLabel('Maximum websites attempted').fill('1');
  await page.getByRole('button',{name:'Start research'}).click();
  await expect(page.getByLabel('Unprocessed candidates')).toContainText('2 discovered candidates remain unprocessed',{timeout:90000});
  await expect(page.getByRole('button',{name:'Continue saved candidates'})).toBeVisible();
  await page.getByLabel('Additional website attempts').selectOption('20');
  await page.getByRole('button',{name:'Continue saved candidates'}).click();
  await expect(page.getByLabel('Unprocessed candidates')).toContainText('0 discovered candidates remain unprocessed',{timeout:90000});
  await expect(page.getByRole('button',{name:'Continue saved candidates'})).toHaveCount(0);
  await page.getByRole('button',{name:'Needs review',exact:true}).click();
  await expect(page.getByText('Not assessed — website budget reached',{exact:true})).toHaveCount(0);
  const pending=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download all qualifying results (.xlsx)'}).click();
  expect((await pending).suggestedFilename()).toMatch(/\.xlsx$/);
});

test('explicit profile coverage and sidebar cleanup on every view', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Username',{exact:true}).fill(process.env.SCOUT_TEST_USER!);
  await page.getByLabel('Password',{exact:true}).fill(process.env.SCOUT_TEST_PASSWORD!);
  await page.getByRole('button',{name:'Sign in →'}).click();
  const consulting=page.locator('.profile-choice').filter({has:page.getByRole('checkbox',{name:'Marketing consulting',exact:true})});
  await expect(consulting).toContainText('b2b_marketing_consultant');
  await expect(consulting).not.toContainText('marketing_agency');
  const agencies=page.locator('.profile-choice').filter({has:page.getByRole('checkbox',{name:'Marketing agencies & services',exact:true})});
  for(const key of ['marketing_agency','advertising_agency','internet_marketing_service','b2b_marketing_consultant'])await expect(agencies).toContainText(key);
  await expect(page.getByRole('checkbox',{name:'Marketing agencies & services',exact:true})).not.toBeChecked();
  await page.getByRole('checkbox',{name:'Marketing agencies & services',exact:true}).check();
  await expect(page.getByRole('checkbox',{name:'Marketing consulting',exact:true})).not.toBeChecked();
  for(const view of ['New research','Run history','Business profiles']){
    await page.getByRole('button',{name:view,exact:false}).first().click();
    await expect(page.getByText('Evidence, at every step.',{exact:true})).toHaveCount(0);
    await expect(page.locator('.source-note')).toHaveCount(0);
    await expect(page.getByRole('button',{name:'Sign out',exact:true})).toBeVisible();
  }
  await expect(page.getByRole('heading',{name:'Marketing agencies & services',exact:true})).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.getByRole('button',{name:'New research',exact:false}).first().click();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.screenshot({path:'test-results/profile-coverage-mobile.png',fullPage:true});
  await page.setViewportSize({width:1280,height:900});
  await page.screenshot({path:'test-results/profile-coverage-desktop.png',fullPage:true});
});

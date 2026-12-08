// Local reporting only. No application requests, research jobs or source downloads.
// Usage: node scripts/render-dataset-overview.mjs <timestamped-package-folder>
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const require = createRequire(new URL('../apps/web/package.json', import.meta.url));
const { chromium } = require('@playwright/test');

const text = (value) => value == null ? '' : Array.isArray(value)
  ? value.map(text).join('; ') : typeof value === 'object' ? JSON.stringify(value) : String(value);
const escape = (value) => text(value).replace(/[&<>"']/g, (char) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[char]));
const list = (value) => Array.isArray(value) ? value : [];
const link = (value, label = 'Source') => {
  try {
    const url = new URL(value);
    if (!['https:', 'http:'].includes(url.protocol) || !url.hostname || url.username || url.password) return '';
    return `<a href="${escape(url.href)}">${escape(label)}</a>`;
  } catch { return ''; }
};
const paragraph = (value, className = '') => value ? `<p${className ? ` class="${className}"` : ''}>${escape(value)}</p>` : '';
const table = (headers, rows, className = '') => `<table class="${className}"><thead><tr>${headers.map((h) => `<th>${escape(h)}</th>`).join('')}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
const section = (heading, body) => body ? `<section><h2>${escape(heading)}</h2>${body}</section>` : '';

/** Pure layout builder. Counts, source notices and actual preview values come from metadata. */
export function renderHtml(metadata) {
  const overview = metadata.overview;
  if (!overview || typeof overview !== 'object') throw new Error('metadata.json must contain an overview object.');
  for (const field of ['scope', 'counts', 'availability', 'preview', 'fields', 'attributions']) {
    if (!Array.isArray(overview[field]) || !overview[field].length) throw new Error(`overview.${field} must be a non-empty array.`);
  }
  const title = overview.title || 'CompanyScout dataset overview';
  const runId = metadata.run_id || overview.scope.find((row) => /run\s*id/i.test(row.label))?.value || '';
  const footer = (number) => `<footer><span>CompanyScout · saved research snapshot${runId ? ` · ${escape(runId)}` : ''}</span><strong>${number} / 3</strong></footer>`;
  const page = (number, label, body) => `<article class="page" aria-label="Page ${number}"><div class="page-content"><div class="brand">COMPANYSCOUT <span>DATASET DOCUMENTATION</span></div><div class="page-title"><div class="eyebrow">${escape(label)}</div><h1>${escape(number === 1 ? title : number === 2 ? 'Records and field availability' : 'Interpretation and provenance')}</h1></div>${body}</div>${footer(number)}</article>`;
  const scope = table(['Setting', 'Saved value'], overview.scope.map((row) => [escape(row.label), escape(row.value)]), 'scope-table');
  const counts = `<div class="counts">${overview.counts.map((row) => `<div class="metric"><strong>${escape(row.value)}</strong><span>${escape(row.label)}</span>${row.note ? `<small>${escape(row.note)}</small>` : ''}</div>`).join('')}</div>`;
  const process = list(overview.process).map((step, index) => typeof step === 'string'
    ? paragraph(step) : `<div class="process-step"><b>${index + 1}. ${escape(step.title)}</b>${paragraph(step.text)}</div>`).join('');
  const availability = table(['Field', 'Origin', 'Available', 'Interpretation'], overview.availability.map((row) => [
    escape(row.field), escape(row.origin), escape(row.total == null ? row.present : `${text(row.present)} / ${text(row.total)}`), escape(row.note),
  ]), 'availability-table');
  const preview = table(['Business / listing', 'Source', 'Recorded status', 'Website', 'Priority / note'], overview.preview.map((row) => [
    escape(row.name), escape(row.source), escape(row.status), link(row.website, row.website) || escape(row.website), escape(row.note ?? row.priority),
  ]), 'preview-table');
  const poleposition = overview.poleposition ? `<div class="callout"><strong>${escape(overview.poleposition.title || 'PolePosition in this snapshot')}</strong>${paragraph(overview.poleposition.text)}</div>` : '';
  const dictionary = table(['Field / group', 'Origin', 'Meaning'], overview.fields.map((row) => [escape(row.field), escape(row.origin), escape(row.meaning)]), 'dictionary-table');
  const limitations = list(overview.limitations).map((value) => `<li>${escape(value)}</li>`).join('');
  const attributions = overview.attributions.map((source) => `<div class="attribution"><strong>${escape(source.name)}</strong>${paragraph(source.text)}<div class="source-links">${[link(source.url), link(source.license_url, 'Licence'), ...list(source.links).map((item) => typeof item === 'string' ? link(item) : link(item.url, item.label || 'Source'))].filter(Boolean).join(' · ')}</div></div>`).join('');
  const inventory = list(overview.inventory).length ? `<p class="inventory">${overview.inventory.map((item) => `<b>${escape(item.file)}</b>${item.description ? ` — ${escape(item.description)}` : ''}`).join(' · ')}</p>` : '';
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"><title>${escape(title)}</title><style>
    @page { size: A4; margin: 0; }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; color: #203047; background: #e9eef4; font-family: Arial, Helvetica, sans-serif; font-size: 10pt; line-height: 1.28; }
    .page { width: 210mm; height: 297mm; margin: 0 auto 6mm; padding: 12mm 15mm 16mm; position: relative; background: white; break-after: page; page-break-after: always; }
    .page:last-child { break-after: auto; page-break-after: auto; margin-bottom: 0; }
    .page-content { height: 269mm; }
    .brand { font-size: 10pt; font-weight: bold; letter-spacing: 1.1px; color: #17365d; border-bottom: 1.5pt solid #17365d; padding-bottom: 3mm; margin-bottom: 5mm; }
    .brand span { float: right; color: #66758a; font-size: 8pt; letter-spacing: .7px; padding-top: 1px; }
    .eyebrow { color: #64758c; font-size: 8.5pt; font-weight: bold; text-transform: uppercase; letter-spacing: .8px; margin-bottom: 1.5mm; }
    h1 { font-size: 22pt; line-height: 1.1; color: #17365d; margin: 0 0 4mm; letter-spacing: -.4px; }
    h2 { color: #17365d; font-size: 11.5pt; line-height: 1.2; margin: 4mm 0 2mm; }
    p { margin: 0 0 2.5mm; }
    section { break-inside: avoid; }
    table { border-collapse: collapse; width: 100%; margin-bottom: 2mm; table-layout: fixed; font-size: 10pt; line-height: 1.2; }
    th { background: #17365d; color: white; text-align: left; font-weight: bold; padding: 2mm; }
    td { padding: 1.7mm 2mm; vertical-align: top; border-bottom: .5pt solid #dee5ed; }
    tbody tr:nth-child(even) { background: #f1f5f9; }
    td, th, a, .metric, footer, p, li { overflow-wrap: anywhere; }
    tr { break-inside: avoid; }
    a { color: #24598b; text-decoration: underline; }
    .scope-table th:first-child { width: 29%; }
    .counts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 2mm; margin: 3mm 0; }
    .metric { background: #f0f5fa; border-left: 2pt solid #2b567f; padding: 2.5mm 3mm; }
    .metric strong { display: block; font-size: 18pt; color: #17365d; line-height: 1.1; }
    .metric span { display: block; margin-top: 1mm; font-weight: bold; font-size: 9.5pt; }
    .metric small { display: block; font-size: 8.5pt; color: #596b80; margin-top: 1mm; line-height: 1.2; }
    .subtitle { color: #52657b; margin-bottom: 3mm; }
    .callout { background: #edf4f9; border-left: 2pt solid #39698f; padding: 2.5mm 3mm; margin: 3mm 0; }
    .callout p:last-child { margin-bottom: 0; }
    .process-step { margin-bottom: 2mm; }
    .process-step p { margin-top: 1mm; }
    .availability-table th:nth-child(1) { width: 24%; }
    .availability-table th:nth-child(2) { width: 15%; }
    .availability-table th:nth-child(3) { width: 15%; }
    .preview-table th:nth-child(1) { width: 27%; }
    .preview-table th:nth-child(2) { width: 11%; }
    .preview-table th:nth-child(3) { width: 18%; }
    .preview-table th:nth-child(4) { width: 26%; }
    .preview-table th:nth-child(5) { width: 18%; }
    .dictionary-table th:nth-child(1) { width: 26%; }
    .dictionary-table th:nth-child(2) { width: 18%; }
    ul { margin: 0 0 2.5mm; padding-left: 4mm; }
    li { margin-bottom: 1mm; }
    .attribution { margin-bottom: 2.5mm; }
    .attribution p { margin: .8mm 0; }
    .source-links, .inventory { font-size: 9pt; line-height: 1.2; }
    footer { position: absolute; left: 15mm; right: 15mm; bottom: 8mm; border-top: .5pt solid #cbd6e3; padding-top: 2mm; display: flex; justify-content: space-between; gap: 5mm; font-size: 8pt; color: #62758b; }
    footer strong { flex-shrink: 0; }
    @media print { html, body { background: white; print-color-adjust: exact; -webkit-print-color-adjust: exact; } .page { margin: 0; } }
  </style></head><body>${
    page(1, 'Scope and saved run', paragraph(overview.subtitle, 'subtitle') + scope + counts + section('From public listing to saved result', process) + paragraph(overview.coverage_note, 'callout'))
  }${
    page(2, 'Actual saved data', section('Field availability', availability) + paragraph(overview.availability_note) + section('Small preview — full candidate set is exported', preview) + paragraph(overview.preview_note) + poleposition + section('Deduplication and counts', paragraph(overview.deduplication)))
  }${
    page(3, 'Definitions, limits and reuse', dictionary + section('Important limitations', limitations ? `<ul>${limitations}</ul>` : '') + section('Sources and attribution', attributions) + section('Package contents', inventory))
  }</body></html>`;
}

export async function renderPackage(packageFolder) {
  const folder = path.resolve(packageFolder);
  const metadata = JSON.parse(await fs.readFile(path.join(folder, 'metadata.json'), 'utf8'));
  const working = path.join(path.dirname(folder), '_working', path.basename(folder));
  await fs.mkdir(working, { recursive: true });
  const htmlPath = path.join(working, 'overview.html');
  const pdfPath = path.join(folder, 'dataset_overview.pdf');
  await fs.writeFile(htmlPath, renderHtml(metadata), 'utf8');
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ offline: true, viewport: { width: 1100, height: 1400 }, serviceWorkers: 'block' });
    await context.route('**/*', (route) => /^https?:/i.test(route.request().url()) ? route.abort('blockedbyclient') : route.continue());
    const page = await context.newPage();
    await page.goto(pathToFileURL(htmlPath).href, { waitUntil: 'load' });
    await page.emulateMedia({ media: 'print' });
    await page.evaluate(() => document.fonts.ready);
    const layout = await page.evaluate(() => [...document.querySelectorAll('.page')].map((sheet, index) => {
      const content = sheet.querySelector('.page-content');
      const clipped = [...sheet.querySelectorAll('td, th, .metric')].filter((node) => node.scrollWidth > node.clientWidth + 2).map((node) => node.textContent.slice(0, 90));
      return { page: index + 1, used_px: content.scrollHeight, available_px: content.clientHeight, horizontal_clipping: clipped };
    }));
    if (layout.length !== 3 || layout.some((item) => item.used_px > item.available_px + 2 || item.horizontal_clipping.length)) {
      throw new Error('Overview does not fit three readable A4 pages; shorten overview prose/preview without omitting export rows. ' + JSON.stringify(layout));
    }
    const bytes = await page.pdf({ format: 'A4', preferCSSPageSize: true, printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 }, tagged: true });
    await fs.writeFile(pdfPath, bytes);
    return { pdf: pdfPath, html: htmlPath, bytes: bytes.length, pages: layout.length, layout, note: 'Final PDF raster inspection is a separate required validation.' };
  } finally {
    await browser.close();
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  if (process.argv.length !== 3) {
    console.error('Usage: node scripts/render-dataset-overview.mjs <timestamped-package-folder>');
    process.exitCode = 1;
  } else {
    try { console.log(JSON.stringify(await renderPackage(process.argv[2]), null, 2)); }
    catch (error) { console.error(error.message); process.exitCode = 1; }
  }
}

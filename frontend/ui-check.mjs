import { chromium } from '@playwright/test';
import fs from 'node:fs';
const account = JSON.parse(fs.readFileSync('../local-data/ui-check.json', 'utf8'));
const browser = await chromium.launch({ headless: true, channel: 'msedge' });
let stage = 'open';
let page;
try {
  page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto('http://127.0.0.1:5174');
  await page.getByLabel('Email', { exact: true }).fill(account.email);
  await page.getByLabel('Password', { exact: true }).fill(account.password);
  await page.getByRole('button', { name: 'Log in', exact: true }).last().click();
  stage = 'login';
  await page.getByRole('heading', { name: 'Evidence chat' }).waitFor();
  await page.getByRole('button', { name: /text-invoice.pdf/ }).waitFor({ timeout: 60000 });
  await page.getByPlaceholder('Ask an evidence-backed question').fill('What is the invoice total?');
  await page.getByRole('button', { name: 'Ask', exact: true }).click();
  stage = 'chat';
  await page.getByRole('button', { name: /Open source/ }).first().click({ timeout: 60000 });
  const dialog = page.getByRole('dialog');
  stage = 'citation';
  await dialog.getByRole('heading', { name: /Page 1/ }).waitFor();
  await dialog.locator('img').evaluate(img => img.decode());
  const highlights = await dialog.locator('svg rect').count();
  if (!highlights) throw new Error('No passage highlights');
  await page.screenshot({ path: '../evaluation/runs/a4-citation-desktop.png' });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: '../evaluation/runs/a4-citation-mobile.png' });
  const overflow = await dialog.evaluate(el => el.scrollWidth > el.clientWidth + 2);
  if (overflow) throw new Error('Citation dialog overflows on mobile');
  const download = page.waitForEvent('download');
  stage = 'download';
  await dialog.getByRole('button', { name: 'Download original' }).click();
  const file = await download;
  if (!file.suggestedFilename().endsWith('.pdf')) throw new Error('Original download failed');
  await page.keyboard.press('Escape');
  if (await page.getByRole('dialog').count()) throw new Error('Escape did not close viewer');
  console.log(`CITATION_BROWSER=PASS; highlights=${highlights}; original_download=PASS; mobile=PASS; escape=PASS`);
} catch (error) {
  console.log('UI_CHECK=FAIL; stage=' + stage + '; ' + error.name);
  if (page && stage !== 'login' && stage !== 'open') await page.screenshot({ path: '../evaluation/runs/ui-failure.png' });
  process.exitCode = 1;
} finally {
  await browser.close();
}

const puppeteer = require('puppeteer');

(async () => {
  console.log('Starting puppeteer script...');
  const browser = await puppeteer.launch({ headless: true });
  const page = await browser.newPage();
  
  // Intercept console logs
  page.on('console', msg => {
    console.log(`[BROWSER_CONSOLE] ${msg.text()}`);
  });

  console.log('Navigating to localhost:3002...');
  await page.goto('http://localhost:3002', { waitUntil: 'networkidle2' });

  // Wait for login or ensure we are on chat page
  // The user should already be logged in (stored in localStorage) or we might need to set localStorage
  // The instructions say "create a brand-new session via 'New Chat'". Let's just inject a fake login if needed.
  await page.evaluate(() => {
    if (!localStorage.getItem('user_profile')) {
      localStorage.setItem('user_profile', JSON.stringify({ user_id: 'frank_lee', full_name: 'Frank Lee', role: 'Developer' }));
    }
    if (!localStorage.getItem('auth_token')) {
      localStorage.setItem('auth_token', 'fake-token');
    }
  });
  await page.reload({ waitUntil: 'networkidle2' });

  console.log('Clicking "New Chat"...');
  // Wait for the "New Chat" button
  await page.waitForSelector('button, div', { text: /New Chat/i, timeout: 5000 }).catch(() => {});
  
  // Evaluate click
  await page.evaluate(() => {
    const btns = Array.from(document.querySelectorAll('button, div, span'));
    const btn = btns.find(b => b.textContent.includes('New Chat'));
    if (btn) btn.click();
  });

  console.log('Typing message and sending...');
  // Wait for textarea
  await page.waitForSelector('textarea');
  await page.type('textarea', 'hello');
  await page.keyboard.press('Enter');

  // Wait 2 seconds to observe console
  console.log('Waiting 2 seconds...');
  await new Promise(r => setTimeout(r, 2000));
  
  console.log('Done.');
  await browser.close();
})();

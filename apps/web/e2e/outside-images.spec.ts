// Text the app is given, a model's answer or a person's message, can name an image on another host.
// Fetching it would tell that host who is reading, so the app shows a link and fetches nothing. A
// channel message is drawn by the same renderer as an answer, and a test can type one.
import { expect, test } from '@playwright/test';

test('an outside image shows as a link, and no other host is asked for anything', async ({
  page,
}) => {
  const asked: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).hostname !== 'localhost') asked.push(request.url());
  });
  await page.goto('/channels/general');
  const message = page.getByRole('textbox', { name: 'Message' });
  await message.fill(
    'See ![the trend](https://outside.example/a.png), <img src="https://outside.example/b.png"> ' +
      'and <b style="background: url(https://outside.example/c.png)">this</b>.',
  );
  await message.press('Enter');

  const link = page.getByRole('link', { name: 'Image: the trend' });
  await expect(link).toHaveAttribute('href', 'https://outside.example/a.png');
  await expect(page.getByRole('link', { name: 'Image', exact: true })).toBeVisible();
  await expect(page.getByText('and this.')).toBeVisible();
  expect(asked).toEqual([]);
});

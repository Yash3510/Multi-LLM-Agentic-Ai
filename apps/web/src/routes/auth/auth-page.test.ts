// What the sign-in page asks the data source, and where each answer leaves the person.
import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { ServerError } from '$lib/data/server';
import Page from './+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
const { goto } = await import('$app/navigation');

/** Opens the page on a server with no account and sends the first-account form. */
async function setUp() {
  vi.spyOn(data, 'setupStatus').mockResolvedValue({ firstAccount: true, signUp: false });
  const page = render(Page);
  await vi.waitFor(() => page.getByLabelText('Setup code'));
  for (const [label, value] of [
    ['Setup code', '7Q4M-0K2D-9XHT-B3VN'],
    ['Name', 'Ada Lovelace'],
    ['Email', 'ada@example.com'],
    ['Password', 'correct-horse-7781'],
  ])
    await fireEvent.input(page.getByLabelText(label), { target: { value } });
  await fireEvent.click(page.getByRole('button', { name: 'Create admin account' }));
  return page;
}

afterEach(() => vi.restoreAllMocks());

describe('the sign-in page', () => {
  it('stays on sign-in when the server cannot be asked whether it has an account', async () => {
    // An unhandled rejection would fail the run.
    const asked = vi
      .spyOn(data, 'setupStatus')
      .mockRejectedValue(new ServerError('unreachable', "Can't reach the 4CE server."));
    const { getByRole } = render(Page);
    await vi.waitFor(() => expect(asked).toHaveBeenCalled());
    await new Promise((done) => setTimeout(done));
    expect(getByRole('heading', { name: 'Sign in to 4CE' })).toBeTruthy();
  });

  it('makes the first account with the setup code and opens the app', async () => {
    const create = vi.spyOn(data, 'createFirstAccount').mockResolvedValue({
      id: 'u-ada',
      name: 'Ada Lovelace',
      email: 'ada@example.com',
      role: 'admin',
    });
    await setUp();
    await vi.waitFor(() => expect(goto).toHaveBeenCalledWith('/', { invalidateAll: true }));
    expect(create).toHaveBeenCalledWith(
      'Ada Lovelace',
      'ada@example.com',
      'correct-horse-7781',
      '7Q4M-0K2D-9XHT-B3VN',
    );
  });

  it('turns to sign-in when someone else has set the server up, saying so', async () => {
    const message = 'This server is already set up. Sign in instead.';
    vi.spyOn(data, 'createFirstAccount').mockRejectedValue(
      new ServerError('setup_done', message, 409),
    );
    const { getByRole, queryByLabelText } = await setUp();
    await vi.waitFor(() => getByRole('heading', { name: 'Sign in to 4CE' }));
    expect(getByRole('alert').textContent).toContain(message);
    expect(queryByLabelText('Setup code')).toBeNull();
  });
});

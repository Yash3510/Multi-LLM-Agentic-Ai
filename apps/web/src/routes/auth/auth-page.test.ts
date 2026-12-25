// What the sign-in page asks the data source, and where each answer leaves the person.
import { fireEvent, render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { ServerError } from '$lib/data/server';
import Page from './+page.svelte';

vi.mock('$app/navigation', () => ({ goto: vi.fn() }));
// The sign-in page's own address, whose query says where to go after signing in.
const address = vi.hoisted(() => ({ url: new URL('http://localhost/auth') }));
vi.mock('$app/state', () => ({ page: address }));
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

/** Opens the page on a set-up server that takes sign-ups, or not, once it has answered. */
async function open(signUp: boolean) {
  const asked = vi.spyOn(data, 'setupStatus').mockResolvedValue({ firstAccount: false, signUp });
  const page = render(Page);
  await vi.waitFor(() => expect(asked).toHaveBeenCalled());
  await new Promise((done) => setTimeout(done));
  return page;
}

/** Follows the sign-up link and sends its form. */
async function askForAccount() {
  const page = await open(true);
  await fireEvent.click(page.getByRole('button', { name: 'Create an account' }));
  for (const [label, value] of [
    ['Name', 'Ravi Kumar'],
    ['Email', 'ravi@example.com'],
    ['Password', 'correct-horse-7781'],
  ])
    await fireEvent.input(page.getByLabelText(label), { target: { value } });
  await fireEvent.click(page.getByRole('button', { name: 'Create account' }));
  return page;
}

afterEach(() => {
  address.url = new URL('http://localhost/auth');
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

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

  it('goes back to the address asked for before signing in', async () => {
    address.url = new URL('http://localhost/auth?return=%2Fledger%3Fat%3D3');
    vi.spyOn(data, 'signIn').mockResolvedValue({
      id: 'u-ada',
      name: 'Ada Lovelace',
      email: 'ada@example.com',
      role: 'admin',
    });
    const page = await open(false);
    await fireEvent.input(page.getByLabelText('Email'), { target: { value: 'ada@example.com' } });
    await fireEvent.input(page.getByLabelText('Password'), { target: { value: 'correct-horse' } });
    await fireEvent.click(page.getByRole('button', { name: 'Sign in' }));
    await vi.waitFor(() =>
      expect(goto).toHaveBeenCalledWith('/ledger?at=3', { invalidateAll: true }),
    );
  });

  it.each([true, false])('offers an account only where sign-up is open (%s)', async (signUp) => {
    const { queryAllByRole } = await open(signUp);
    expect(queryAllByRole('button', { name: 'Create an account' })).toHaveLength(signUp ? 1 : 0);
  });

  it('signs a new account up and opens the app, which sends it to wait', async () => {
    const create = vi.spyOn(data, 'signUp').mockResolvedValue({
      id: 'u-ravi',
      name: 'Ravi Kumar',
      email: 'ravi@example.com',
      role: 'pending',
    });
    await askForAccount();
    await vi.waitFor(() => expect(goto).toHaveBeenCalledWith('/', { invalidateAll: true }));
    expect(create).toHaveBeenCalledWith('Ravi Kumar', 'ravi@example.com', 'correct-horse-7781');
  });

  it('goes back to sign-in, offering no account, when sign-up has been turned off', async () => {
    const message = "This server doesn't take sign-ups. Ask an admin for an account.";
    vi.spyOn(data, 'signUp').mockRejectedValue(new ServerError('signup_closed', message, 403));
    const { getByRole, queryByRole } = await askForAccount();
    await vi.waitFor(() => getByRole('heading', { name: 'Sign in to 4CE' }));
    expect(getByRole('alert').textContent).toContain(message);
    expect(queryByRole('button', { name: 'Create an account' })).toBeNull();
    expect(goto).not.toHaveBeenCalled();
  });

  it('turns to the first-account form when the server has no account yet', async () => {
    const message = 'This server has no account yet. Set it up with its setup code first.';
    vi.spyOn(data, 'signUp').mockRejectedValue(new ServerError('setup_needed', message, 409));
    const { getByRole, getByLabelText } = await askForAccount();
    await vi.waitFor(() => getByRole('heading', { name: 'Get started with 4CE' }));
    // The blank code is what is missing now, not the password.
    expect(getByLabelText('Setup code').getAttribute('aria-invalid')).toBe('true');
    expect(getByLabelText('Password').getAttribute('aria-invalid')).toBe('false');
    expect(getByRole('alert').textContent).toContain(message);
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

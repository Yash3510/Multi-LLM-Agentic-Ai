import { fireEvent, render, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import type { AdminUser, DataSource } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import PeopleList from './PeopleList.svelte';

const setup = async () => {
  const source = createFakeSource({ pace: 0 });
  await source.addUser({
    name: 'Ravi Kumar',
    email: 'ravi@plant.test',
    password: 'demo-only-3',
    role: 'user',
  });
  await source.addUser({
    name: 'Meera Iyer',
    email: 'meera@plant.test',
    password: 'demo-only-4',
    role: 'pending',
  });
  return { source, ...render(PeopleList, { props: { source } }) };
};

describe('people list (admin F9 to F27)', () => {
  it('lists people with their roles, searches and sorts', async () => {
    const { findByText, getByRole, queryByText, getAllByRole } = await setup();
    expect(await findByText('Ravi Kumar')).toBeTruthy();
    expect(getByRole('button', { name: 'Change User Role: Pending' })).toBeTruthy();
    await fireEvent.input(getByRole('textbox', { name: 'Search' }), { target: { value: 'meera' } });
    await waitFor(() => expect(queryByText('Ravi Kumar')).toBeNull());
    await fireEvent.click(getByRole('button', { name: 'Clear search' }));
    await fireEvent.click(getByRole('button', { name: 'Name' }));
    const names = getAllByRole('row')
      .slice(1)
      .map((row) => within(row).getAllByRole('cell')[0].textContent?.trim());
    expect(names).toEqual([...names].sort((a, b) => (a ?? '').localeCompare(b ?? '')));
  });

  it('deletes a person only after typing their email, and can undo', async () => {
    const { findByText, findByRole, queryByText, source } = await setup();
    const row = (await findByText('Ravi Kumar')).closest('tr') as HTMLElement;
    await fireEvent.click(within(row).getByRole('button', { name: 'Delete User' }));
    const dialog = await findByRole('alertdialog');
    const confirm = within(dialog).getByRole('button', { name: 'Delete' });
    expect((confirm as HTMLButtonElement).disabled).toBe(true);
    await fireEvent.input(within(dialog).getByRole('textbox'), {
      target: { value: 'ravi@plant.test' },
    });
    expect((confirm as HTMLButtonElement).disabled).toBe(false);
    await fireEvent.click(confirm);
    await waitFor(() => expect(queryByText('Ravi Kumar')).toBeNull());
    await fireEvent.click(await findByRole('button', { name: 'Undo' }));
    expect(await findByText('Ravi Kumar')).toBeTruthy();
    expect((await source.adminLedger())[0].action).toBe('user.restore');
  });

  it('offers no delete for admins', async () => {
    const { findAllByRole } = await setup();
    const rows = await findAllByRole('row');
    const admin = rows.find((row) => row.textContent?.includes('Admin')) as HTMLElement;
    expect(within(admin).queryByRole('button', { name: 'Delete User' })).toBeNull();
  });
});

describe('people pager and chats (admin F25, F45 to F49)', () => {
  it('pages at 30 people and opens a person’s chats', async () => {
    const source = createFakeSource({ pace: 0 });
    for (let index = 0; index < 31; index++) {
      await source.addUser({
        name: `Person ${index}`,
        email: `p${index}@plant.test`,
        password: 'demo-only-x',
        role: 'user',
      });
    }
    const { findByRole, getAllByRole, getByRole, findByText } = render(PeopleList, {
      props: { source },
    });
    await findByRole('navigation', { name: 'Pages' });
    expect(getAllByRole('row')).toHaveLength(31);
    await fireEvent.click(getByRole('button', { name: '2' }));
    await waitFor(() => expect(getAllByRole('row')).toHaveLength(4));
    const row = getAllByRole('row')[1];
    await fireEvent.click(within(row).getByRole('button', { name: 'Chats' }));
    expect(await findByText('This person has no chats.')).toBeTruthy();
  });
});

describe('people from a server (WP-UI-15, part 5)', () => {
  const HOUR = 3_600_000;
  // What a server knows: when each person joined and last signed in, but not when they last acted.
  const person = (name: string, hours?: number): AdminUser => ({
    id: name,
    name,
    email: `${name.toLowerCase()}@example.com`,
    role: 'user',
    created: new Date(2026, 11, 1),
    ...(hours === undefined ? {} : { lastSignIn: new Date(Date.now() - hours * HOUR) }),
  });
  const list = (over: Partial<DataSource>) =>
    render(PeopleList, { props: { source: { ...createFakeSource({ pace: 0 }), ...over } } });

  it('says when each last signed in, and sorts by it, with nobody shown as online', async () => {
    const { findByRole, getByRole, getAllByRole, queryByTitle } = list({
      listUsers: async () => [person('Ada', 0), person('Grace', 5), person('Alan')],
    });
    expect((await findByRole('row', { name: /^Ada/ })).textContent).toContain(
      'Signed in a few seconds ago',
    );
    expect(getByRole('row', { name: /^Alan/ }).textContent).toContain('Never signed in');
    expect(queryByTitle('Online')).toBeNull();
    const names = () =>
      getAllByRole('row')
        .slice(1)
        .map((row) => within(row).getAllByRole('cell')[0].textContent?.trim());
    await fireEvent.click(getByRole('button', { name: 'Last Active' }));
    expect(names()).toEqual(['Alan', 'Grace', 'Ada']);
    await fireEvent.click(getByRole('button', { name: 'Last Active' }));
    expect(names()).toEqual(['Ada', 'Grace', 'Alan']);
  });

  it('shows why the list was refused, and lists people once it is read again', async () => {
    const listUsers = vi
      .fn<DataSource['listUsers']>()
      .mockRejectedValueOnce(new Error('This needs the Admin role.'))
      .mockResolvedValue([person('Ada', 1)]);
    const { findByRole, queryByRole, queryByText, rerender } = list({ listUsers });
    expect((await findByRole('alert')).textContent).toBe('This needs the Admin role.');
    expect(queryByText('Loading…')).toBeNull();
    await rerender({ version: 1 });
    expect(await findByRole('row', { name: /^Ada/ })).toBeTruthy();
    expect(queryByRole('alert')).toBeNull();
  });

  it('says why a person was not deleted, and keeps them listed', async () => {
    const { findByRole, getByRole, queryByRole } = list({
      listUsers: async () => [person('Ada', 1)],
      deleteUser: async () => {
        throw new Error("The server doesn't delete people.");
      },
    });
    await findByRole('row', { name: /^Ada/ });
    await fireEvent.click(getByRole('button', { name: 'Delete User' }));
    const dialog = await findByRole('alertdialog');
    await fireEvent.input(within(dialog).getByRole('textbox'), {
      target: { value: 'ada@example.com' },
    });
    await fireEvent.click(within(dialog).getByRole('button', { name: 'Delete' }));
    expect((await findByRole('alert')).textContent).toBe("The server doesn't delete people.");
    expect(getByRole('row', { name: /^Ada/ })).toBeTruthy();
    expect(queryByRole('button', { name: 'Undo' })).toBeNull();
  });
});

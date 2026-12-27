// The People page counts the people on its tabs; when the list is refused the tabs go without a
// count and the list says why.
import { render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data as source } from '$lib/data';
import Page from './+page.svelte';

const open = () => {
  const data = { tab: 'overview', user: undefined, chats: [] };
  return render(Page, { props: { data, params: { tab: 'overview' } } });
};

afterEach(() => vi.restoreAllMocks());

describe("the People page's counts", () => {
  it('are of the people listed', async () => {
    const ada = { id: 'a', name: 'Ada', email: 'ada@example.com', role: 'admin' as const };
    vi.spyOn(source, 'listUsers').mockResolvedValue([{ ...ada, created: new Date() }]);
    expect(await open().findByRole('link', { name: /^Overview\s*1$/ })).toBeTruthy();
  });

  it('are left out when the list is refused, which the list explains', async () => {
    vi.spyOn(source, 'listUsers').mockRejectedValue(new Error('This needs the Admin role.'));
    const { findByRole, getByRole } = open();
    expect((await findByRole('alert')).textContent).toBe('This needs the Admin role.');
    expect(getByRole('link', { name: 'Overview' })).toBeTruthy();
  });
});

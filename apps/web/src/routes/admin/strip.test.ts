import { render, within } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { describe, expect, it, vi } from 'vitest';
import type { User } from '$lib/data';
import Layout from './+layout.svelte';

vi.mock('$app/state', () => ({ page: { url: new URL('http://localhost/admin/skills') } }));

const strip = (role: User['role']) => {
  const { getByRole, unmount } = render(Layout, {
    props: {
      data: { user: { id: 'u-1', name: 'Asha Rao', email: 'asha@example.test', role }, chats: [] },
      params: {},
      children: createRawSnippet(() => ({ render: () => '<p>A page</p>' })),
    },
  });
  const nav = within(getByRole('navigation', { name: 'Admin' }));
  const shown = [...nav.queryAllByRole('link'), ...nav.queryAllByRole('button')];
  const words = shown.map((one) => one.textContent?.trim());
  unmount();
  return words;
};

describe('the admin strip', () => {
  it('shows each person only the pages they may open', () => {
    expect(strip('admin')).toEqual([
      'Users',
      'Skills',
      'Evaluations',
      'Functions',
      'Notices',
      'Settings',
    ]);
    // Only a Skill Approver gets this far without being an Admin (access.ts).
    expect(strip('user')).toEqual(['Skills']);
  });
});

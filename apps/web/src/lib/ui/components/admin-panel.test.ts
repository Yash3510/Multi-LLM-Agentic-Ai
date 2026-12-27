import { fireEvent, render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { DataSource } from '$lib/data';
import { createFakeSource } from '$lib/data/fake';
import { PANELS } from '$lib/ui/admin-panels';
import { dismiss, toasts } from '$lib/ui/toast.svelte';
import AdminPanel from './AdminPanel.svelte';

const NOTE = 'Sign-up is off on this server (FOURCE_SIGNUP=off), whatever this switch says.';
const REFUSAL = 'This needs the Admin role.';

/** The Authentication panel on a source that answers these settings calls its own way. */
const open = (calls: Partial<DataSource>) =>
  render(AdminPanel, {
    props: {
      source: { ...createFakeSource({ pace: 0 }), ...calls },
      panel: PANELS.authentication,
    },
  });
const shown = () => toasts.list.map(({ message, kind }) => ({ message, kind }));

afterEach(() => {
  for (const one of [...toasts.list]) dismiss(one.id);
});

describe('the sign-up switch in Admin, Authentication', () => {
  it('says so when the server itself keeps sign-up off', async () => {
    const view = open({ getAdminSettings: vi.fn(async () => ({ SERVER_SIGNUP: 'off' })) });
    expect(await view.findByText(NOTE)).toBeTruthy();
  });

  it.each([{ SERVER_SIGNUP: 'approval' }, {}])('says nothing with %o', async (stored) => {
    const view = open({ getAdminSettings: vi.fn(async () => stored) });
    expect(await view.findByRole('switch', { name: 'New Sign Ups' })).toBeTruthy();
    expect(view.queryByText(NOTE)).toBeNull();
  });

  it('shows why the panel could not be read', async () => {
    open({ getAdminSettings: vi.fn().mockRejectedValue(new Error(REFUSAL)) });
    await waitFor(() => expect(shown()).toEqual([{ message: REFUSAL, kind: 'error' }]));
  });

  it('shows why a save was refused, and no success', async () => {
    const view = open({ saveAdminSettings: vi.fn().mockRejectedValue(new Error(REFUSAL)) });
    await view.findByRole('switch', { name: 'New Sign Ups' });
    await fireEvent.click(view.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(shown()).toEqual([{ message: REFUSAL, kind: 'error' }]));
  });
});

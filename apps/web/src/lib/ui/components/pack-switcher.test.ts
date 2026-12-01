import { render } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import PackSwitcher from './PackSwitcher.svelte';

vi.mock('$app/navigation', () => ({ invalidateAll: vi.fn() }));

describe('PackSwitcher', () => {
  it("shows the working pack's title and tier alone while it is the only active pack", async () => {
    const { findByText, queryByRole } = render(PackSwitcher);
    expect(await findByText('Core · tier 1')).toBeTruthy();
    expect(queryByRole('button', { name: 'Core · tier 1' })).toBeNull();
  });

  it('offers a menu of the active packs once there are more', async () => {
    await data.setPackActive('batch-checks', true);
    const { findByRole } = render(PackSwitcher);
    expect(await findByRole('button', { name: 'Core · tier 1' })).toBeTruthy();
  });
});

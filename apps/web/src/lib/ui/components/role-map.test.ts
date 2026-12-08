import { render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import { createFakeSource } from '$lib/data/fake';
import RoleMap from './RoleMap.svelte';

describe('the role map', () => {
  it("shows each active pack's name for every core role", async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setPackActive('batch-checks', true);
    const { findByRole, getAllByRole, getByRole } = render(RoleMap, { props: { source } });
    const reviewer = await findByRole('row', { name: /^Reviewer/ });
    const cells = (row: HTMLElement) =>
      [...row.querySelectorAll('th, td')].map((one) => one.textContent?.trim());
    expect(cells(reviewer)).toEqual(['Reviewer', 'Reviewer', 'Release reviewer']);
    expect(cells(getByRole('row', { name: /^Author/ }))).toEqual(['Author', 'Author', 'Author']);
    expect(getAllByRole('columnheader').map((one) => one.textContent?.trim())).toEqual([
      'Core role',
      'Core',
      'Batch checks',
    ]);
    expect(getAllByRole('row')).toHaveLength(9);
  });
});

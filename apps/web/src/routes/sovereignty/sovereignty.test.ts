import { render } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { data, type Sovereignty } from '$lib/data';
import { formatDateTime } from '$lib/ui/format';
import Page from './+page.svelte';

const state: Sovereignty = {
  external: 0,
  sampledAt: '2026-12-01T08:00:00.000Z',
  canary: { result: 'blocked', at: '2026-12-01T07:30:00.000Z' },
  audit: [
    { surface: "4CE's configuration", verdict: 'PASS' },
    { surface: 'Connectors', verdict: 'FAIL', detail: 'A connector is on without an approval' },
  ],
  auditedAt: '2026-12-01T07:00:00.000Z',
  defaultDeny: true,
  connectors: [],
};
const page = (shown: Sovereignty) =>
  render(Page, { props: { data: { sovereignty: shown, user: undefined, chats: [] }, params: {} } });

describe('the Sovereignty page', () => {
  afterEach(() => vi.restoreAllMocks());

  it('follows the live count as new samples arrive', async () => {
    vi.spyOn(data, 'getSovereignty').mockResolvedValue({ ...state, external: 2 });
    const { getByRole, findByText } = page(state);
    expect(getByRole('region', { name: 'Sovereignty view' }).textContent).toContain(
      '0 external connections',
    );
    expect(await findByText('2 external connections')).toBeTruthy();
  });

  it('shows the count, the canary, the last sample, the surface audit and the firewall', () => {
    const { getByRole, getByText } = page(state);
    const view = getByRole('region', { name: 'Sovereignty view' });
    expect(view.textContent).toContain('0 external connections');
    expect(view.textContent).toContain(
      `Canary blocked, ${formatDateTime('2026-12-01T07:30:00.000Z')}`,
    );
    expect(view.textContent).toContain(`Last sample ${formatDateTime('2026-12-01T08:00:00.000Z')}`);
    expect(getByRole('listitem', { name: "4CE's configuration" }).textContent).toContain('Pass');
    const failing = getByRole('listitem', { name: 'Connectors' });
    expect(failing.textContent).toContain('Fail');
    expect(failing.textContent).toContain('A connector is on without an approval');
    expect(getByText(/Default deny/).textContent).toContain('on');
    expect(getByText('No connector or web broker is switched on.')).toBeTruthy();
  });

  it('says it could not check when the monitor gives no count, never zero', () => {
    const { getByRole } = page({ ...state, external: undefined, sampledAt: undefined });
    const view = getByRole('region', { name: 'Sovereignty view' });
    expect(view.textContent).toContain('Could not check');
    expect(view.textContent).not.toContain('0 external connections');
  });

  it('shows a connector switched on, in amber, with where it may reach', () => {
    const { getByRole } = page({
      ...state,
      connectors: [{ name: 'Cloud model', destinations: ['api.example.test'] }],
    });
    const connector = getByRole('listitem', { name: 'Cloud model' });
    expect(connector.textContent).toContain('api.example.test');
    expect(connector.hasAttribute('data-switched-on')).toBe(true);
  });
});

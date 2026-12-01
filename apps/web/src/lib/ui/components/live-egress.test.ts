import { render } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import LiveEgress from './LiveEgress.svelte';

describe('LiveEgress', () => {
  it('shows the egress pill with the live count once the store has answered', async () => {
    const { findByRole } = render(LiveEgress);
    expect(
      await findByRole('link', {
        name: 'Egress: 0 external connections. Open the Sovereignty page.',
      }),
    ).toBeTruthy();
  });
});

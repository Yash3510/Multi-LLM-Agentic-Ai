import { fireEvent, render, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import { FieldError } from '$lib/data';
import { formatDateTime } from '$lib/ui/format';
import EvidenceViewer from './EvidenceViewer.svelte';

const box = { x: 0.3, y: 0.2, width: 0.25, height: 0.05 };
const evidence = {
  id: 'ev-1',
  name: 'CASE-0142 second batch report',
  kind: 'Batch report',
  pages: [{ image: 'data:image/svg+xml,%3Csvg%2F%3E', width: 600, height: 800 }],
  reader: 'qwen/qwen3-8b',
  observations: [
    { id: 'ob-1', index: 1, page: 1, box, label: 'Batch', value: 'Second', confidence: 1 },
    {
      id: 'ob-2',
      index: 2,
      page: 1,
      box,
      label: 'Ratio',
      value: '82.5',
      unit: '%',
      confidence: 0.86,
    },
  ],
};

const twoPages = {
  ...evidence,
  pages: [...evidence.pages, ...evidence.pages],
  observations: [
    ...evidence.observations,
    {
      id: 'ob-3',
      index: 3,
      page: 2,
      box,
      label: 'Temperature',
      value: '21',
      unit: '°C',
      confidence: 0.74,
    },
  ],
};

describe('EvidenceViewer', () => {
  it('moves between pages, the list following the page shown', async () => {
    const { getByRole, getByText, queryByRole } = render(EvidenceViewer, {
      props: { evidence: twoPages },
    });
    expect(getByText('Page 1 of 2')).toBeTruthy();
    expect(getByRole('button', { name: 'Previous page' }).hasAttribute('disabled')).toBe(true);
    await fireEvent.click(getByRole('button', { name: 'Next page' }));
    expect(getByRole('img', { name: `Page 2 of ${evidence.name}` })).toBeTruthy();
    expect(getByRole('button', { name: /^3 Temperature/ })).toBeTruthy();
    expect(queryByRole('button', { name: /^1 Batch/ })).toBeNull();
    expect(getByRole('button', { name: 'Next page' }).hasAttribute('disabled')).toBe(true);
  });

  it('opens on the page asked for, or on the page of the box asked for', () => {
    const byPage = render(EvidenceViewer, { props: { evidence: twoPages, page: 2 } });
    expect(byPage.getByRole('img', { name: `Page 2 of ${evidence.name}` })).toBeTruthy();
    byPage.unmount();
    const byBox = render(EvidenceViewer, { props: { evidence: twoPages, page: 1, box: 3 } });
    expect(
      byBox.getByRole('button', { name: 'Box 3: Temperature, 21 °C' }).getAttribute('aria-pressed'),
    ).toBe('true');
    byBox.unmount();
    const outside = render(EvidenceViewer, { props: { evidence: twoPages, page: 7 } });
    expect(outside.getByRole('img', { name: `Page 1 of ${evidence.name}` })).toBeTruthy();
  });

  it('zooms from the page fitting to four times its size, and back', async () => {
    const { getByRole, getByText } = render(EvidenceViewer, { props: { evidence } });
    const zoomIn = getByRole('button', { name: 'Zoom in' });
    const zoomOut = getByRole('button', { name: 'Zoom out' });
    const page = getByRole('img').parentElement;
    expect(getByText('Zoom 100%')).toBeTruthy();
    expect(zoomOut.hasAttribute('disabled')).toBe(true);
    await fireEvent.click(zoomIn);
    expect(getByText('Zoom 150%')).toBeTruthy();
    expect(page?.style.inlineSize).toBe('150%');
    for (let step = 0; step < 3; step += 1) await fireEvent.click(zoomIn);
    expect(getByText('Zoom 400%')).toBeTruthy();
    expect(zoomIn.hasAttribute('disabled')).toBe(true);
    await fireEvent.click(zoomOut);
    expect(getByText('Zoom 300%')).toBeTruthy();
  });

  it('names the page as a region, for its page and zoom', async () => {
    const { getByRole } = render(EvidenceViewer, { props: { evidence: twoPages, page: 2 } });
    expect(getByRole('region', { name: 'Page 2 of 2, zoom 100%' })).toBeTruthy();
    await fireEvent.click(getByRole('button', { name: 'Zoom in' }));
    expect(getByRole('region', { name: 'Page 2 of 2, zoom 150%' })).toBeTruthy();
  });

  it('offers Verify on what is not yet verified, and says who verified the rest and when', async () => {
    const at = '2026-10-08T08:20:00.000Z';
    const [batch, ratio] = evidence.observations;
    const read = {
      ...evidence,
      observations: [{ ...batch, verified: { by: 'Asha Rao', at } }, ratio],
    };
    const onverify = vi.fn();
    const { getByRole, getByText, queryAllByRole } = render(EvidenceViewer, {
      props: { evidence: read, onverify },
    });
    expect(getByText(`Verified by Asha Rao, ${formatDateTime(at)}`)).toBeTruthy();
    expect(queryAllByRole('button', { name: /^Verify / })).toHaveLength(1);
    await fireEvent.click(getByRole('button', { name: 'Verify 2: Ratio' }));
    expect(onverify).toHaveBeenCalledWith(ratio);
  });

  it('drops the check prompt and the dashed box once verified, keeping the confidence', () => {
    const [batch, ratio] = evidence.observations;
    const verified = { by: 'Asha Rao', at: '2026-11-27T14:00:00.000Z' };
    const read = { ...evidence, observations: [batch, { ...ratio, verified }] };
    const { getByRole } = render(EvidenceViewer, { props: { evidence: read } });
    const row = getByRole('button', { name: /^2 Ratio/ });
    expect(row.textContent).not.toContain('check');
    expect(row.textContent).toContain('86%');
    expect(getByRole('button', { name: 'Box 2: Ratio, 82.5 %' }).hasAttribute('data-unsure')).toBe(
      false,
    );
  });

  it('opens Correct with what was read, and sends what was entered', async () => {
    const [batch, ratio] = evidence.observations;
    const read = { ...evidence, observations: [batch, { ...ratio, units: ['%', '‰'] }] };
    const oncorrect = vi.fn();
    const { getByRole, queryByRole } = render(EvidenceViewer, {
      props: { evidence: read, oncorrect },
    });
    await fireEvent.click(getByRole('button', { name: 'Correct 2: Ratio' }));
    const value = getByRole('textbox', { name: 'Value' });
    expect(value).toHaveProperty('value', '82.5');
    await fireEvent.input(value, { target: { value: '85' } });
    await fireEvent.click(getByRole('button', { name: 'Save' }));
    expect(oncorrect).toHaveBeenCalledWith(read.observations[1], '85', '%');
    expect(queryByRole('textbox', { name: 'Value' })).toBeNull();
  });

  it('returns focus to the row after Cancel or a saved correction', async () => {
    const { getByRole } = render(EvidenceViewer, { props: { evidence, oncorrect: vi.fn() } });
    const row = () => getByRole('button', { name: /^2 Ratio/ });
    await fireEvent.click(getByRole('button', { name: 'Correct 2: Ratio' }));
    await fireEvent.click(getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(document.activeElement).toBe(row()));
    await fireEvent.click(getByRole('button', { name: 'Correct 2: Ratio' }));
    await fireEvent.click(getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(document.activeElement).toBe(row()));
  });

  it('shows a refused correction on its field', async () => {
    const oncorrect = vi.fn().mockRejectedValue(new FieldError('value', 'Enter a number.'));
    const { getByRole, findByText } = render(EvidenceViewer, { props: { evidence, oncorrect } });
    await fireEvent.click(getByRole('button', { name: 'Correct 2: Ratio' }));
    await fireEvent.click(getByRole('button', { name: 'Save' }));
    expect(await findByText('Enter a number.')).toBeTruthy();
    expect(getByRole('textbox', { name: 'Value' }).getAttribute('aria-invalid')).toBe('true');
  });

  it('says who corrected an observation and what was read', () => {
    const [batch, ratio] = evidence.observations;
    const at = '2026-11-30T09:00:00.000Z';
    const corrected = {
      value: '85',
      read: { value: '82.5', unit: '%' },
      verified: { by: 'Asha Rao', at },
    };
    const read = { ...evidence, observations: [batch, { ...ratio, ...corrected }] };
    const { getByRole, getByText } = render(EvidenceViewer, { props: { evidence: read } });
    expect(getByText(`Corrected by Asha Rao, ${formatDateTime(at)} (read as 82.5 %)`)).toBeTruthy();
    expect(getByRole('button', { name: 'Box 2: Ratio, 85 %' })).toBeTruthy();
  });

  it('offers no Verify without a way to verify', () => {
    const { queryAllByRole } = render(EvidenceViewer, { props: { evidence } });
    expect(queryAllByRole('button', { name: /^Verify / })).toHaveLength(0);
  });

  it('shows no page controls for evidence with one page', () => {
    const { queryByRole } = render(EvidenceViewer, { props: { evidence } });
    expect(queryByRole('button', { name: 'Next page' })).toBeNull();
  });

  it('keeps the selected box and its row in step, either way', async () => {
    const { getByRole } = render(EvidenceViewer, { props: { evidence } });
    const box2 = getByRole('button', { name: 'Box 2: Ratio, 82.5 %' });
    const row1 = getByRole('button', { name: /^1 Batch/ });
    await fireEvent.click(box2);
    expect(getByRole('button', { name: /^2 Ratio/ }).getAttribute('aria-pressed')).toBe('true');
    await fireEvent.click(row1);
    expect(getByRole('button', { name: 'Box 1: Batch, Second' }).getAttribute('aria-pressed')).toBe(
      'true',
    );
    expect(box2.getAttribute('aria-pressed')).toBe('false');
  });

  it('asks for a check on what was read with less than full confidence, and opens on a box', () => {
    const { getByRole } = render(EvidenceViewer, { props: { evidence, box: 2 } });
    expect(getByRole('button', { name: /^2 Ratio/ }).textContent).toContain('check');
    expect(getByRole('button', { name: /^1 Batch/ }).textContent).not.toContain('check');
    expect(getByRole('button', { name: 'Box 2: Ratio, 82.5 %' }).getAttribute('aria-pressed')).toBe(
      'true',
    );
  });
});

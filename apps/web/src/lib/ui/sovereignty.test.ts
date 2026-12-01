import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { EVERY_MS, live, watchSovereignty } from './sovereignty.svelte';

describe('the live sovereignty store', () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('asks on a 3-second beat while anything watches, and stops when nothing does', async () => {
    vi.useFakeTimers();
    const ask = vi.spyOn(data, 'getSovereignty');
    const stopOne = watchSovereignty();
    const stopTwo = watchSovereignty();
    expect(ask).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(EVERY_MS * 2);
    expect(ask).toHaveBeenCalledTimes(3);
    expect(live.facts?.external).toBe(0);
    stopOne();
    await vi.advanceTimersByTimeAsync(EVERY_MS);
    expect(ask).toHaveBeenCalledTimes(4);
    stopTwo();
    await vi.advanceTimersByTimeAsync(EVERY_MS * 3);
    expect(ask).toHaveBeenCalledTimes(4);
  });
});

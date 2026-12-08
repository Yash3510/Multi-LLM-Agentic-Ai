import { afterEach, describe, expect, it, vi } from 'vitest';
import { data } from '$lib/data';
import { EVERY_MS, live, watchSovereignty } from './sovereignty.svelte';

describe('the live sovereignty store', () => {
  let hidden = false;
  const show = (now: boolean) => {
    hidden = !now;
    document.dispatchEvent(new Event('visibilitychange'));
  };
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden });

  afterEach(() => {
    hidden = false;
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

  it('stops asking while the tab is hidden, and asks again at once when it shows', async () => {
    vi.useFakeTimers();
    const ask = vi.spyOn(data, 'getSovereignty');
    const stop = watchSovereignty();
    expect(ask).toHaveBeenCalledTimes(1);
    show(false);
    await vi.advanceTimersByTimeAsync(EVERY_MS * 5);
    expect(ask).toHaveBeenCalledTimes(1);
    show(true);
    expect(ask).toHaveBeenCalledTimes(2);
    await vi.advanceTimersByTimeAsync(EVERY_MS);
    expect(ask).toHaveBeenCalledTimes(3);
    stop();
    show(false);
    show(true);
    await vi.advanceTimersByTimeAsync(EVERY_MS * 2);
    expect(ask).toHaveBeenCalledTimes(3);
  });

  it('starts hidden without asking, and asks once the tab shows', async () => {
    vi.useFakeTimers();
    const ask = vi.spyOn(data, 'getSovereignty');
    hidden = true;
    const stop = watchSovereignty();
    await vi.advanceTimersByTimeAsync(EVERY_MS * 2);
    expect(ask).not.toHaveBeenCalled();
    show(true);
    expect(ask).toHaveBeenCalledTimes(1);
    stop();
  });
});

import { describe, expect, it } from 'vitest';
import { appHref } from './app-href';

describe('appHref', () => {
  it('resolves any in-app path, keeping its search and hash', () => {
    expect(appHref('/workspace/knowledge')).toBe('/workspace/knowledge');
    expect(appHref('/c/abc?x=1#y')).toBe('/c/abc?x=1#y');
  });

  it('keeps every segment as written, even one shaped like a route group or holding brackets', () => {
    expect(appHref('/evidence/(draft)')).toBe('/evidence/(draft)');
    expect(appHref('/runs/x[y]z/audit')).toBe('/runs/x[y]z/audit');
  });
});

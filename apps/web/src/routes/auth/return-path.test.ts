// The address opened after signing in comes from the sign-in page's own query, which anyone can
// write: only an address inside the app may be followed.
import { describe, expect, it } from 'vitest';
import { returnPath } from './return-path';

/** The value as the page reads it from `?return=` written this way in an address. */
const fromQuery = (written: string) => new URLSearchParams(`return=${written}`).get('return');

describe('the return path', () => {
  it('keeps a path inside the app, with its query and hash', () => {
    expect(returnPath('/ledger?at=3')).toBe('/ledger?at=3');
    expect(returnPath('/workspace/knowledge#files')).toBe('/workspace/knowledge#files');
  });

  // Each other host has a path of its own, which would show if it were kept.
  it.each([
    'https://x.test/ledger',
    '//x.test/ledger',
    '/\\x.test/ledger',
    // The URL parser drops tabs and newlines, which leaves "//x.test".
    '/\t/x.test/ledger',
    fromQuery('/%09/x.test/ledger'),
    fromQuery('/%0a/x.test/ledger'),
    // The app's own origin, but a path that would be read as another host when opened.
    '/.//x.test',
    'http://[',
    // The sign-in page, in each spelling the router opens it by.
    '/auth?return=/',
    '/auth/',
    '/auth/?return=/auth/',
    '/%61uth',
    fromQuery('%2F%2561uth%2F'),
    // An escape that doesn't decode.
    '/%',
    null,
  ])('goes home instead of to %j', (value) => {
    expect(returnPath(value)).toBe('/');
  });
});

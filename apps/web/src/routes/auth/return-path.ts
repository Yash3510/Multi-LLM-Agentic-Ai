// Where signing in leads: the `return` query of the sign-in page's address, which the root load
// writes for someone signed out, and which anyone else can write too.
import { resolve } from '$app/paths';
import type { PathnameWithSearchOrHash, ResolvedPathname } from '$app/types';
import { appHref } from '$lib/ui/app-href';

/** The path inside the app that `value` names, without the base path; anything else is home. */
export function returnPath(value: string | null): ResolvedPathname {
  if (value === null) return resolve('/');
  let url: URL;
  let route: string;
  try {
    // Parsed as the browser would open it, because checking the string misses spellings of "//".
    url = new URL(value, location.origin);
    // The path as the router matches it, which also opens "/auth/" and "/%61uth" as sign-in.
    route = decodeURI(url.pathname).replace(/\/+$/, '');
  } catch {
    return resolve('/');
  }
  // A path that begins "//" (from "/.//x", say) would be opened as another host's address.
  if (url.origin !== location.origin || url.pathname.startsWith('//') || route === '/auth')
    return resolve('/');
  return appHref((url.pathname + url.search + url.hash) as PathnameWithSearchOrHash);
}

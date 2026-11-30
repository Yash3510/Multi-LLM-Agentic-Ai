// An in-app path with the base path in front. resolve() reads its argument as a route id, so a
// segment shaped like a route group, "(x)", was dropped and one holding "[x]" read as a
// parameter. A path already names its segments, so only the base path goes in front, as
// resolve('/') gives it. An id inside a path is encoded where the path is built
// (encodeURIComponent), so a "?", "#" or "%" in it stays part of its segment.
import { resolve } from '$app/paths';
import type { PathnameWithSearchOrHash, ResolvedPathname } from '$app/types';

// resolve('/') ends in "/", which the path brings again; what is joined is still a resolved path.
export const appHref = (path: PathnameWithSearchOrHash): ResolvedPathname =>
  `${resolve('/').slice(0, -1)}${path}` as ResolvedPathname;

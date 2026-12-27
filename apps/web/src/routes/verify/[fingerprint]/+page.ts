import { data, type Verification } from '$lib/data';
import type { PageLoad } from './$types';

const FINGERPRINT = /^[0-9a-f]{64}$/;

// The code carries the fingerprint and the ledger position (`?at=`). A malformed fingerprint isn't
// looked up, and a lookup that fails is "could not check", never valid. Someone signed out sees
// whether it was released, unchanged, where and when, but not the run, its subject or its approver
// (web-screens.md, open question 4). The server will leave those out itself; a dev build's fake
// doesn't share the server's session, so the page leaves them out too. An account waiting for
// approval sees what someone signed out sees.
export const load: PageLoad = async ({ params, url, parent }) => {
  const fingerprint = params.fingerprint.toLowerCase();
  if (!FINGERPRINT.test(fingerprint))
    return { fingerprint: params.fingerprint, malformed: true, verification: undefined };
  const at = Number(url.searchParams.get('at'));
  let verification: Verification;
  try {
    verification = await data.verifyRelease(
      fingerprint,
      Number.isInteger(at) && at > 0 ? at : undefined,
    );
  } catch {
    verification = { fingerprint, result: 'unchecked' };
  }
  const { user } = await parent();
  if (!user || user.role === 'pending') delete verification.release;
  return { fingerprint, malformed: false, verification };
};

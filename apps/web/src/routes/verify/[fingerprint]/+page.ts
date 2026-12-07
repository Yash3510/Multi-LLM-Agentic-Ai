import { data, type Verification } from '$lib/data';
import type { PageLoad } from './$types';

const FINGERPRINT = /^[0-9a-f]{64}$/;

// The code carries the fingerprint and the ledger position (`?at=`). A malformed fingerprint isn't
// looked up, and a lookup that fails is "could not check", never valid.
export const load: PageLoad = async ({ params, url }) => {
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
  return { fingerprint, malformed: false, verification };
};

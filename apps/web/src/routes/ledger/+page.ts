import { data } from '$lib/data';
import type { PageLoad } from './$types';

// `?at=` names an entry to open.
export const load: PageLoad = async ({ url }) => {
  const at = Number(url.searchParams.get('at'));
  return { ledger: await data.listLedger(), at: Number.isInteger(at) && at > 0 ? at : undefined };
};

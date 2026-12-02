import { data, type LedgerGroup } from '$lib/data';
import type { PageLoad } from './$types';

const GROUPS: LedgerGroup[] = [
  'run',
  'decisions',
  'calls',
  'evidence',
  'sign-off',
  'packs',
  'skills',
  'administration',
];

// `?at=` names an entry to open; `?group=`, `?run=`, `?case=` and `?pack=` filter the entries.
export const load: PageLoad = async ({ url }) => {
  const at = Number(url.searchParams.get('at'));
  const named = (key: string) => url.searchParams.get(key) || undefined;
  const group = GROUPS.find((one) => one === url.searchParams.get('group'));
  return {
    ledger: await data.listLedger(),
    at: Number.isInteger(at) && at > 0 ? at : undefined,
    filters: { group, run: named('run'), case: named('case'), pack: named('pack') },
  };
};

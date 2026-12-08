import { error } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params }) => {
  const draft = await data.getDraft(params.packId);
  if (!draft?.rules.some((one) => one.id === params.ruleId))
    error(404, 'That rule is not in a draft; start one in Pack Studio.');
  return { draft, ruleId: params.ruleId };
};

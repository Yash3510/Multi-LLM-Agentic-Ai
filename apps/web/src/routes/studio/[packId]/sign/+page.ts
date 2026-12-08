import { error } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params }) => {
  const draft = await data.getDraft(params.packId);
  if (!draft) error(404, 'There is no draft of this pack to sign; start one in Pack Studio.');
  return { draft };
};

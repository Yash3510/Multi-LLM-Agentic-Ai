import { error } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params }) => {
  const found = await data.getCase(params.caseId);
  if (!found) error(404, 'Case not found');
  return { case: found };
};

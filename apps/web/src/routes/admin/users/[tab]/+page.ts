import { error } from '@sveltejs/kit';
import type { PageLoad } from './$types';

export const load: PageLoad = ({ params }) => {
  if (!['overview', 'groups', 'access'].includes(params.tab)) error(404, 'Not found');
  return { tab: params.tab };
};

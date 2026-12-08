import { error } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params }) => {
  const pack = await data.getPack(params.packId);
  if (!pack) error(404, 'Pack not found');
  return { pack };
};

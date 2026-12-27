import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

// A prompt (workspace F95) or tool; a missing one goes back to its list. A knowledge base's old
// address goes to Knowledge (WP-UI-09, part 5), a skill's to the admin's Skills (WP-SK-05, part 9).
export const load: PageLoad = async ({ params }) => {
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (params.tab === 'skills') redirect(307, '/admin/skills');
  if (params.tab === 'prompts') {
    const prompt = await data.getPrompt(params.id);
    if (!prompt) redirect(307, '/workspace/prompts');
    return { tab: 'prompts' as const, prompt };
  }
  if (params.tab === 'tools') {
    const tool = await data.getTool(params.id);
    // A tool the person cannot change does not open (F109).
    if (!tool?.writable) redirect(307, '/workspace/tools');
    return { tab: 'tools' as const, tool };
  }
  error(404, 'Not found');
};

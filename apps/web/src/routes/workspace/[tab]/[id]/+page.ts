import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

// A prompt (workspace F95), skill or tool; a missing one goes back to its list. A knowledge base's
// old address goes to Knowledge (WP-UI-09, part 5).
export const load: PageLoad = async ({ params }) => {
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (params.tab === 'prompts') {
    const prompt = await data.getPrompt(params.id);
    if (!prompt) redirect(307, '/workspace/prompts');
    return { tab: 'prompts' as const, prompt };
  }
  if (params.tab === 'skills') {
    const skill = await data.getSkill(params.id);
    if (!skill) redirect(307, '/workspace/skills');
    return { tab: 'skills' as const, skill };
  }
  if (params.tab === 'tools') {
    const tool = await data.getTool(params.id);
    // A tool the person cannot change does not open (F109).
    if (!tool?.writable) redirect(307, '/workspace/tools');
    return { tab: 'tools' as const, tool };
  }
  error(404, 'Not found');
};

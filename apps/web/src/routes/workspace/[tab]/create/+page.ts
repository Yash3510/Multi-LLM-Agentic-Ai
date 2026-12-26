import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

// Each tab's create page (workspace F32). The model editor waits for its lookups first (F34),
// all but the base models (+page.svelte asks for those), its knowledge picker offering Knowledge's
// collections. A new knowledge base is a new
// collection on Knowledge now (WP-UI-09, part 5).
export const load: PageLoad = async ({ params, fetch }) => {
  if (params.tab === 'models') {
    const [{ collections }, tools, skills] = await Promise.all([
      data.listCollections(fetch),
      data.listTools(),
      data.listSkills(),
    ]);
    const knowledge = collections.map(({ id, name, description }) => ({ id, name, description }));
    // Switched-off skills are not offered in the editor's picker (F44).
    const active = skills.filter((skill) => skill.active);
    return { tab: 'models' as const, editor: { knowledge, tools, skills: active } };
  }
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (params.tab === 'skills') return { tab: 'skills' as const };
  if (params.tab === 'tools') return { tab: 'tools' as const };
  if (params.tab === 'prompts') {
    return { tab: 'prompts' as const, prompts: await data.listPrompts() };
  }
  error(404, 'Not found');
};

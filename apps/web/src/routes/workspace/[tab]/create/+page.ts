import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

// Each tab's create page (workspace F32). The model editor waits for its lookups first (F34),
// all but the base models, its knowledge picker offering Knowledge's collections. A new knowledge base is a new
// collection on Knowledge now (WP-UI-09, part 5).
export const load: PageLoad = async ({ params }) => {
  if (params.tab === 'models') {
    // Not awaited: a model server still loading its model can keep this list waiting for minutes.
    const baseModels = data.listBaseModels();
    const [{ collections }, tools, skills] = await Promise.all([
      data.listCollections(),
      data.listTools(),
      data.listSkills(),
    ]);
    const knowledge = collections.map(({ id, name, description }) => ({ id, name, description }));
    // Switched-off skills are not offered in the editor's picker (F44).
    const active = skills.filter((skill) => skill.active);
    return { tab: 'models' as const, editor: { baseModels, knowledge, tools, skills: active } };
  }
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (params.tab === 'skills') return { tab: 'skills' as const };
  if (params.tab === 'tools') return { tab: 'tools' as const };
  if (params.tab === 'prompts') {
    return { tab: 'prompts' as const, prompts: await data.listPrompts() };
  }
  error(404, 'Not found');
};

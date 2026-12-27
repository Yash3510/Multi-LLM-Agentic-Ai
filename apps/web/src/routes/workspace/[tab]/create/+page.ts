import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { PageLoad } from './$types';

// Each tab's create page (workspace F32). The model editor waits for its lookups first (F34),
// all but the base models (+page.svelte asks for those), its knowledge picker offering
// Knowledge's collections. A new knowledge base is a new collection on Knowledge now
// (WP-UI-09, part 5), and a skill is installed on the admin's Skills (WP-SK-05, part 9).
export const load: PageLoad = async ({ params, fetch }) => {
  if (params.tab === 'models') {
    const [{ collections }, tools, skills] = await Promise.all([
      data.listCollections(fetch),
      data.listTools(),
      data.listInstalledSkills(),
    ]);
    const knowledge = collections.map(({ id, name, description }) => ({ id, name, description }));
    // Only approved skills are offered in the editor's picker (WP-SK-05, part 9).
    const approved = skills
      .filter((skill) => skill.status === 'approved')
      .map(({ id, name, description }) => ({ id, name, description }));
    return { tab: 'models' as const, editor: { knowledge, tools, skills: approved } };
  }
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (params.tab === 'skills') redirect(307, '/admin/skills');
  if (params.tab === 'tools') return { tab: 'tools' as const };
  if (params.tab === 'prompts') {
    return { tab: 'prompts' as const, prompts: await data.listPrompts() };
  }
  error(404, 'Not found');
};

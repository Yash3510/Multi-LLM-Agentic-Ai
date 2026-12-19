import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { WorkspaceTab } from '$lib/data';
import type { PageLoad } from './$types';

const TABS: WorkspaceTab[] = ['models', 'prompts', 'skills', 'tools'];
const isTab = (value: string): value is WorkspaceTab => TABS.some((tab) => tab === value);

export const load: PageLoad = async ({ params }) => {
  // The workspace's knowledge is Knowledge's collections now (WP-UI-09, part 5).
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (!isTab(params.tab)) error(404, 'Not found');
  const [models, prompts, skills, tools] = await Promise.all([
    params.tab === 'models' ? data.listModels() : [],
    params.tab === 'prompts' ? data.listPrompts() : [],
    params.tab === 'skills' ? data.listSkills() : [],
    params.tab === 'tools' ? data.listTools() : [],
  ]);
  return { tab: params.tab, models, prompts, skills, tools };
};

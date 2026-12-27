import { error, redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import type { WorkspaceTab } from '$lib/data';
import type { PageLoad } from './$types';

const TABS: WorkspaceTab[] = ['models', 'prompts', 'tools'];
const isTab = (value: string): value is WorkspaceTab => TABS.some((tab) => tab === value);

export const load: PageLoad = async ({ params }) => {
  // The workspace's knowledge is Knowledge's collections now (WP-UI-09, part 5), and its skills
  // are the admin's (WP-SK-05, part 9).
  if (params.tab === 'knowledge') redirect(307, '/knowledge');
  if (params.tab === 'skills') redirect(307, '/admin/skills');
  if (!isTab(params.tab)) error(404, 'Not found');
  const [models, prompts, tools] = await Promise.all([
    params.tab === 'models' ? data.listModels() : [],
    params.tab === 'prompts' ? data.listPrompts() : [],
    params.tab === 'tools' ? data.listTools() : [],
  ]);
  return { tab: params.tab, models, prompts, tools };
};

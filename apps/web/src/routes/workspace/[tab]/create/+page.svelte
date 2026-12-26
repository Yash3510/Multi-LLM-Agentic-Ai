<script lang="ts">
  // New model (F32): the editor, then back to the list once saved. New prompt: the list with the
  // create dialog open; closing it goes to the plain list.
  import { goto } from '$app/navigation';
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import { data as source, type WorkspaceItem } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import CreatePromptDialog from '$lib/ui/components/CreatePromptDialog.svelte';
  import ModelEditor from '$lib/ui/components/ModelEditor.svelte';
  import PromptList from '$lib/ui/components/PromptList.svelte';
  import SkillEditor from '$lib/ui/components/SkillEditor.svelte';
  import ToolEditor from '$lib/ui/components/ToolEditor.svelte';
  import { toast } from '$lib/ui/toast.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  // Asked for here, not in the load: a model server still loading its model can keep the list
  // waiting for minutes, and the page opens without it. The picker fills when it arrives.
  let baseModels = $state<WorkspaceItem[]>();
  $effect(() => {
    if (data.tab !== 'models') return;
    void source.listBaseModels().then(
      (all) => (baseModels = all),
      (error: Error) => {
        baseModels = [];
        toast(error.message, 'error');
      },
    );
  });

  const back = (tab: 'models' | 'prompts' | 'skills' | 'tools') =>
    goto(resolve(`/workspace/${tab}`), { invalidateAll: true });
</script>

<svelte:head
  ><title
    >{{
      models: 'Models',
      prompts: 'Prompts',
      skills: 'Skills',
      tools: 'Tools',
    }[data.tab]} /
    {m.app_name()}</title
  ></svelte:head
>

{#if data.tab === 'models'}
  <ModelEditor
    {...data.editor}
    {baseModels}
    onsave={async (record) => {
      await source.saveModel(record);
      await back('models');
    }}
  />
{:else if data.tab === 'tools'}
  <ToolEditor {source} draft={page.state.toolDraft} onsaved={() => back('tools')} />
{:else if data.tab === 'skills'}
  <SkillEditor {source} draft={page.state.skillDraft} onsaved={() => back('skills')} />
{:else if data.tab === 'prompts'}
  <PromptList
    prompts={data.prompts}
    me={data.user?.email}
    onopen={(id) => goto(resolve('/workspace/[tab]/[id]', { tab: 'prompts', id }))}
  />
  <CreatePromptDialog
    open
    onclose={() => back('prompts')}
    oncreate={async (draft) => {
      await source.createPrompt(draft);
      await back('prompts');
    }}
  />
{/if}

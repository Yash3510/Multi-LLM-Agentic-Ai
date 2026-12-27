<script lang="ts">
  import { data as source } from '$lib/data';
  import { m } from '$lib/i18n/generated/messages.js';
  import PromptPage from '$lib/ui/components/PromptPage.svelte';
  import ToolEditor from '$lib/ui/components/ToolEditor.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
</script>

<svelte:head
  ><title>{data.tab === 'prompts' ? data.prompt.name : data.tool.name} / {m.app_name()}</title
  ></svelte:head
>

{#if data.tab === 'tools'}
  {#key data.tool.id}<ToolEditor tool={data.tool} {source} />{/key}
{:else}
  {#key data.prompt.id}<PromptPage prompt={data.prompt} {source} />{/key}
{/if}

<script lang="ts">
  // Evaluations (admin look §13a): Leaderboard and Feedback with their counts.
  import { data as source } from '$lib/data';
  import { baseModelsFrom } from '$lib/ui/base-models';
  import { leaderboardRows } from '$lib/ui/evaluations';
  import AdminSection from '$lib/ui/components/AdminSection.svelte';
  import FeedbackList from '$lib/ui/components/FeedbackList.svelte';
  import Leaderboard from '$lib/ui/components/Leaderboard.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();

  let models = $state<number>();
  let feedback = $state<number>();

  // Neither count waits for the model list, which can take minutes while a model loads.
  const listing = baseModelsFrom(source);
  void source.leaderboard().then(async (entries) => {
    if (entries.length) models = leaderboardRows([], entries).length;
    models = leaderboardRows(await listing, entries).length;
  });
  void source.listFeedback().then((records) => (feedback = records.length));
</script>

<AdminSection
  label="Evaluations"
  roomy
  items={[
    {
      href: '/admin/evaluations/leaderboard',
      label: 'Leaderboard',
      count: models,
      current: data.tab === 'leaderboard',
    },
    {
      href: '/admin/evaluations/feedback',
      label: 'Feedback',
      count: feedback,
      current: data.tab === 'feedback',
    },
  ]}
>
  {#if data.tab === 'leaderboard'}
    <Leaderboard {source} oncount={(count) => (models = count)} />
  {:else}
    <FeedbackList {source} oncount={(count) => (feedback = count)} />
  {/if}
</AdminSection>

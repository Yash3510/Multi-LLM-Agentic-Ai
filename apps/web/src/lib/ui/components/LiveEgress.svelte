<script lang="ts">
  // The egress pill fed with the live count: it watches the sovereignty store while shown, so the
  // pill itself stays presentational and its caller polls (EgressIndicator). A monitor that isn't
  // running shows as not observed, never as zero.
  import { live, watchSovereignty } from '$lib/ui/sovereignty.svelte';
  import EgressIndicator from './EgressIndicator.svelte';

  $effect(() => watchSovereignty());

  const facts = $derived(live.facts);
</script>

<EgressIndicator
  external={facts ? (facts.external ?? 0) : undefined}
  stale={live.failed || (facts !== undefined && facts.external === undefined)}
/>

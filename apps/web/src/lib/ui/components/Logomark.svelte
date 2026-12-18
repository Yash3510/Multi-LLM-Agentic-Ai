<script lang="ts">
  // The 4CE logomark, from the owner's brand kit and used as shipped: the ink file on light
  // grounds, the white file on dark. Decorative; the link or button around it carries the name.
  // Under a hovered link, button or [data-mark-turn] the mark turns 120°, as on the running app
  // (ADR-0042). The files themselves are never altered. On paper (the audit sheet) it is the ink
  // file alone, in either theme and in print, as paper is a light ground.
  import ink from '$lib/ui/brand/4ce-logomark-ink.svg';
  import white from '$lib/ui/brand/4ce-logomark-white.svg';

  let { size = 22, paper = false }: { size?: number; paper?: boolean } = $props();
</script>

<span class="mark">
  {#if paper}
    <img src={ink} alt="" width={size} height={size} />
  {:else}
    <img src={ink} alt="" width={size} height={size} data-theme="light" />
    <img src={white} alt="" width={size} height={size} data-theme="dark" />
  {/if}
</span>

<style>
  .mark {
    display: inline-grid;
    flex-shrink: 0;
    transition: rotate 700ms cubic-bezier(0.3, 1.25, 0.5, 1);
  }

  @media (hover: hover) and (prefers-reduced-motion: no-preference) {
    :global(:root:not([data-motion='reduce']) :is(a, button, [data-mark-turn]):hover) .mark {
      rotate: 120deg;
    }
  }

  img {
    grid-area: 1 / 1;
    max-inline-size: none;
  }

  img[data-theme='dark'],
  :global([data-theme='dark']) img[data-theme='light'] {
    display: none;
  }

  :global([data-theme='dark']) img[data-theme='dark'] {
    display: block;
  }
</style>

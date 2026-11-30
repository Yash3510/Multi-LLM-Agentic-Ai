<script lang="ts">
  // The evidence viewer (web-screens.md): the page image with numbered observation boxes, and the
  // observation list in step with them. Selecting a box selects its row and the reverse; what was
  // read with less than full confidence is drawn dashed and asks for a check. The list follows the
  // page shown. Zoomed in, the frame scrolls, so panning is the browser's own: wheel, trackpad,
  // touch and scrollbars, and the arrow keys once the page or a box has focus. Given `onverify`
  // and `oncorrect`, an observation not yet verified can be accepted as read or corrected; a
  // verified one says who verified it and when, and a corrected one what was read.
  import { tick, untrack } from 'svelte';
  import { FieldError, type Evidence, type Observation } from '$lib/data';
  import { formatDateTime } from '$lib/ui/format';
  import Icon from '$lib/ui/icons/Icon.svelte';
  import Button from './Button.svelte';
  import Field from './Field.svelte';
  import IconButton from './IconButton.svelte';
  import Select from './Select.svelte';
  import TextInput from './TextInput.svelte';

  type Props = {
    evidence: Evidence;
    /** The page to open, from 1 (the address's `?page=`). */
    page?: number;
    /** The observation number to open with selected, on its page (the address's `?box=`). */
    box?: number;
    /** Accepts an observation as read; without it and `oncorrect`, the list is read-only. */
    onverify?: (observation: Observation) => Promise<void> | void;
    /** Corrects an observation; a `FieldError` it throws shows on that field. */
    oncorrect?: (observation: Observation, value: string, unit?: string) => Promise<void> | void;
  };

  let { evidence, page: asked, box, onverify, oncorrect }: Props = $props();

  // The observation being corrected, what is entered, and refusals by field.
  let correcting = $state<string>();
  let draft = $state({ value: '', unit: '' });
  let refused = $state<Record<string, string>>({});
  let saving = $state(false);
  let valueInput = $state<HTMLInputElement | null>(null);
  $effect(() => valueInput?.focus());

  function startCorrecting(one: Observation) {
    correcting = one.id;
    draft = { value: one.value, unit: one.unit ?? '' };
    refused = {};
  }

  // Closing the form puts focus back on its row, so it never drops to the page.
  const rows: Record<string, HTMLButtonElement | null> = {};
  async function closeCorrecting(one: Observation) {
    correcting = undefined;
    await tick();
    rows[one.id]?.focus();
  }

  async function save(one: Observation) {
    saving = true;
    try {
      await oncorrect?.(one, draft.value, draft.unit || undefined);
      await closeCorrecting(one);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      refused = { [error instanceof FieldError ? error.field : 'form']: message };
    } finally {
      saving = false;
    }
  }

  let verifying = $state<string>();
  async function verify(one: Observation) {
    verifying = one.id;
    try {
      await onverify?.(one);
    } finally {
      verifying = undefined;
    }
  }

  const opened = untrack(() => evidence.observations.find((one) => one.index === box));
  // A page outside the evidence opens the first.
  let current = $state(
    untrack(() => {
      const first = opened?.page ?? asked ?? 1;
      return evidence.pages[first - 1] ? first : 1;
    }),
  );
  let selected = $state(opened?.id);

  const page = $derived(evidence.pages[current - 1]);
  const observations = $derived(evidence.observations.filter((one) => one.page === current));

  // From the page fitting its frame to four times that.
  const ZOOMS = [1, 1.5, 2, 3, 4];
  let zoom = $state(1);
  let frame: HTMLDivElement | undefined = $state();

  // The point at the frame's centre stays there.
  async function zoomBy(step: number) {
    const next = ZOOMS[ZOOMS.indexOf(zoom) + step];
    if (!next || !frame) return;
    const { scrollLeft, scrollTop, scrollWidth, scrollHeight, clientWidth, clientHeight } = frame;
    zoom = next;
    await tick();
    frame.scrollLeft =
      ((scrollLeft + clientWidth / 2) / scrollWidth) * frame.scrollWidth - clientWidth / 2;
    frame.scrollTop =
      ((scrollTop + clientHeight / 2) / scrollHeight) * frame.scrollHeight - clientHeight / 2;
  }

  const percent = (fraction: number) => `${(fraction * 100).toFixed(2)}%`;
  const reading = (one: { value: string; unit?: string }) =>
    [one.value, one.unit].filter(Boolean).join(' ');
  // Read unsure and not yet verified: dashed, and asking for a check. Verified, it is settled.
  const unsure = (one: Observation) => one.confidence < 1 && !one.verified;
</script>

<div class="viewer">
  <div class="pane">
    {#if page}
      <div class="tools">
        {#if evidence.pages.length > 1}
          <IconButton
            icon="caret-left"
            label="Previous page"
            disabled={current === 1}
            onclick={() => (current -= 1)}
          />
          <span class="where" aria-live="polite">Page {current} of {evidence.pages.length}</span>
          <IconButton
            icon="caret-right"
            label="Next page"
            disabled={current === evidence.pages.length}
            onclick={() => (current += 1)}
          />
        {/if}
        <span class="zoom">
          <IconButton
            icon="minus"
            label="Zoom out"
            disabled={zoom === ZOOMS[0]}
            onclick={() => zoomBy(-1)}
          />
          <span class="where" aria-live="polite">Zoom {zoom * 100}%</span>
          <IconButton
            icon="plus"
            label="Zoom in"
            disabled={zoom === ZOOMS.at(-1)}
            onclick={() => zoomBy(1)}
          />
        </span>
      </div>
      <!-- A named region. Current Chrome and Firefox let a scroller with nothing focusable in it take
           focus, so a zoomed page with no boxes still pans by keyboard there; Safari doesn't. -->
      <div
        class="frame"
        bind:this={frame}
        role="region"
        aria-label={`Page ${current} of ${evidence.pages.length}, zoom ${zoom * 100}%`}
        style:aspect-ratio={`${page.width} / ${page.height}`}
      >
        <div
          class="page"
          style:inline-size={`${zoom * 100}%`}
          style:aspect-ratio={`${page.width} / ${page.height}`}
        >
          <img src={page.image} alt={`Page ${current} of ${evidence.name}`} />
          {#each observations as one (one.id)}
            <button
              type="button"
              class="box"
              style:left={percent(one.box.x)}
              style:top={percent(one.box.y)}
              style:width={percent(one.box.width)}
              style:height={percent(one.box.height)}
              aria-label={`Box ${one.index}: ${one.label}, ${reading(one)}`}
              aria-pressed={selected === one.id}
              data-unsure={unsure(one) ? '' : undefined}
              onclick={() => (selected = one.id)}><span class="tab">{one.index}</span></button
            >
          {/each}
        </div>
      </div>
    {/if}
  </div>
  <ol class="list" aria-label="What was read">
    {#each observations as one (one.id)}
      <li>
        <button
          type="button"
          class="row"
          bind:this={rows[one.id]}
          aria-pressed={selected === one.id}
          onclick={() => (selected = one.id)}
        >
          <span class="number">{one.index}</span>
          <span class="label">{one.label}</span>
          <span class="value">{reading(one)}</span>
          <span class="confidence">{Math.round(one.confidence * 100)}%</span>
          {#if unsure(one)}
            <span class="check"><Icon name="observation-unsure" size={14} />check</span>
          {/if}
        </button>
        {#if correcting === one.id}
          <form
            class="after correct"
            onsubmit={(event) => {
              event.preventDefault();
              void save(one);
            }}
          >
            <Field label="Value" error={refused.value}>
              <TextInput bind:value={draft.value} bind:ref={valueInput} />
            </Field>
            {#if one.units?.length}
              <Field label="Unit" error={refused.unit}>
                <Select
                  bind:value={draft.unit}
                  options={one.units.map((unit) => ({ value: unit, label: unit }))}
                />
              </Field>
            {/if}
            {#if refused.form}<p class="refused" role="alert">{refused.form}</p>{/if}
            <span class="actions">
              <Button type="submit" variant="primary" size="small" loading={saving}>Save</Button>
              <Button variant="quiet" size="small" onclick={() => closeCorrecting(one)}
                >Cancel</Button
              >
            </span>
          </form>
        {:else if one.verified}
          <p class="after verified">
            <span class="mark"><Icon name="check" size={14} /></span><span
              >{one.read ? 'Corrected' : 'Verified'} by {one.verified.by}, {formatDateTime(
                one.verified.at,
              )}{one.read ? ` (read as ${reading(one.read)})` : ''}</span
            >
          </p>
        {:else if onverify || oncorrect}
          <div class="after">
            {#if onverify}
              <Button
                variant="secondary"
                size="small"
                aria-label={`Verify ${one.index}: ${one.label}`}
                loading={verifying === one.id}
                onclick={() => verify(one)}>Verify</Button
              >
            {/if}
            {#if oncorrect}
              <Button
                variant="secondary"
                size="small"
                aria-label={`Correct ${one.index}: ${one.label}`}
                onclick={() => startCorrecting(one)}>Correct</Button
              >
            {/if}
          </div>
        {/if}
      </li>
    {:else}
      <li class="none">Nothing was read from this page.</li>
    {/each}
  </ol>
</div>

<style>
  .viewer {
    display: grid;
    grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
    gap: var(--spacing-6);
    align-items: start;
  }

  @media (max-width: 47.99rem) {
    .viewer {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  .pane {
    display: flex;
    flex-direction: column;
    gap: var(--spacing-2);
  }

  .tools {
    display: flex;
    align-items: center;
    gap: var(--spacing-1);
  }

  .where {
    color: var(--color-ink-3);
    font-size: var(--text-small);
    font-variant-numeric: tabular-nums;
  }

  .zoom {
    display: inline-flex;
    align-items: center;
    gap: var(--spacing-1);
    margin-inline-start: auto;
  }

  /* The frame is the page at its fit, and scrolls when zoomed in. Its content box keeps the page's
     aspect ratio, so at 100% nothing scrolls. */
  .frame {
    box-sizing: content-box;
    overflow: auto;
    border: 1px solid var(--color-line-1);
    border-radius: var(--radius-control);
  }

  /* The page keeps its own aspect ratio, so the boxes sit where they were read. */
  .page {
    position: relative;
  }

  .page img {
    display: block;
    inline-size: 100%;
    block-size: 100%;
  }

  /* A box with a numbered tab at its corner; dashed when unsure (design system, observation). */
  .box {
    position: absolute;
    border: 2px solid var(--color-ink-1);
    border-radius: 3px;
  }

  .box[data-unsure] {
    border-style: dashed;
  }

  .box[aria-pressed='true'] {
    box-shadow: var(--shadow-focus);
  }

  .frame:focus-visible,
  .box:focus-visible,
  .row:focus-visible {
    outline: none;
    box-shadow: var(--shadow-focus);
  }

  .tab {
    position: absolute;
    inset: -2px auto auto -2px;
    translate: 0 -100%;
    padding-inline: 4px;
    border-radius: 3px 3px 0 0;
    background-color: var(--color-ink-1);
    color: var(--color-surface-raised);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
  }

  .list {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .row {
    display: grid;
    grid-template-columns: 24px minmax(0, 1fr) auto auto;
    align-items: baseline;
    gap: var(--spacing-1) var(--spacing-3);
    inline-size: 100%;
    padding: var(--spacing-2) var(--spacing-3);
    border-radius: var(--radius-control);
    font-size: var(--text-small);
    text-align: start;
  }

  /* The whole item takes the tint, so a selected row's Verify line sits inside it. */
  .list li:has(> .row:hover),
  .list li:has(> .row[aria-pressed='true']) {
    border-radius: var(--radius-control);
    background-color: var(--color-tint);
  }

  .number,
  .confidence {
    color: var(--color-ink-3);
    font-family: var(--font-mono);
    font-size: var(--text-tag);
  }

  .value {
    color: var(--color-ink-1);
    font-variant-numeric: tabular-nums;
  }

  .check {
    display: inline-flex;
    grid-column: 2 / -1;
    align-items: center;
    gap: var(--spacing-1);
    color: var(--color-caution);
  }

  /* Under a row, lined up with its label: Verify, or who verified it and when. */
  .after {
    display: flex;
    align-items: center;
    gap: var(--spacing-1);
    padding: 0 var(--spacing-3) var(--spacing-2) calc(24px + 2 * var(--spacing-3));
  }

  .verified {
    align-items: flex-start;
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }

  /* The glyph sits on the first line when the line wraps, as a field's error icon does. */
  .mark {
    display: inline-flex;
    align-items: center;
    block-size: 1lh;
  }

  /* The correction form stacks its fields under the row, its actions last. */
  .correct {
    flex-direction: column;
    align-items: stretch;
    gap: var(--spacing-2);
  }

  .actions {
    display: flex;
    gap: var(--spacing-1);
  }

  .refused {
    color: var(--color-stop);
    font-size: var(--text-small);
  }

  .none {
    color: var(--color-ink-3);
    font-size: var(--text-small);
  }
</style>

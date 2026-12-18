<script lang="ts">
  // A QR code (web-screens.md: the receipt and the audit sheet; design system: Audit sheet), drawn
  // from its modules as one SVG path, so nothing is inserted as markup. Dark on white in both
  // themes and in print, with the quiet zone of four modules scanners need.
  import { encode } from 'uqr';

  type Props = {
    /** What it carries: for a record, the verification page's full address. */
    value: string;
    /** What it is, for assistive tech. */
    label: string;
    /** Its width and height in CSS pixels. */
    size?: number;
  };

  let { value, label, size = 112 }: Props = $props();

  const code = $derived(encode(value, { ecc: 'M', border: 4 }));
  const path = $derived(
    code.data
      .flatMap((row, y) => row.flatMap((dark, x) => (dark ? [`M${x} ${y}h1v1h-1z`] : [])))
      .join(''),
  );
</script>

<svg
  class="qr"
  role="img"
  aria-label={label}
  viewBox="0 0 {code.size} {code.size}"
  width={size}
  height={size}
  shape-rendering="crispEdges"
>
  <rect class="light" width={code.size} height={code.size} />
  <path class="dark" d={path} />
</svg>

<style>
  .qr {
    display: block;
    flex: none;
  }

  /* Scanners need dark on light, whichever theme the page is in. */
  .light {
    fill: var(--ref-white);
  }

  .dark {
    fill: var(--ref-black);
  }
</style>

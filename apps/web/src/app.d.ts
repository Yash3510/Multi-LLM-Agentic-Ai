// App-wide types for SvelteKit: https://svelte.dev/docs/kit/types#app.d.ts
import type { ToolDraft } from '$lib/ui/tools';

declare global {
  namespace App {
    interface PageState {
      /** A cloned tool the create page starts from (F111). */
      toolDraft?: ToolDraft;
    }
  }
}

export {};

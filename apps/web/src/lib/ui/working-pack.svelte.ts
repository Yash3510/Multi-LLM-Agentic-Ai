// The working pack (web-screens.md, the pack switcher): its title, tier and words for every
// screen. Switching asks the data source, reloads the pages' data in the new words, and only then
// swaps the shell's, so no screen shows two vocabularies at once; a switch that fails leaves the
// previous pack.
import { invalidateAll } from '$app/navigation';
import { data, type Pack } from '$lib/data';

let pack = $state<Pack>();
let active = $state<Pack[]>([]);
let swaps = $state(0);

/** The working pack, the active packs to choose from, and how many switches there have been. */
export const working = {
  get pack() {
    return pack;
  },
  get active() {
    return active;
  },
  get swaps() {
    return swaps;
  },
};

/** Asks for the working pack and the active ones, as at start or after one is (de)activated. */
export async function loadWorkingPack() {
  const [current, packs] = await Promise.all([data.getWorkingPack(), data.listPacks()]);
  pack = current;
  active = packs.filter((one) => one.active);
}

/** Switches the working pack: the pages' data reloads first, then the words swap. */
export async function chooseWorkingPack(id: string) {
  const next = await data.setWorkingPack(id);
  await invalidateAll();
  pack = next;
  swaps += 1;
}

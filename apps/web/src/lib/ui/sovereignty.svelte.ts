// The sovereignty facts kept current (web-screens.md, Sovereignty: "the count updating as samples
// arrive"): asked of the data source every 3 seconds while anything shows them and the tab is in
// view, and not at all otherwise; a tab coming back into view asks at once.
import { data, type Sovereignty } from '$lib/data';

export const EVERY_MS = 3000;

let latest = $state<Sovereignty>();
let failed = $state(false);
let watchers = 0;
let beat: ReturnType<typeof setInterval> | undefined;

async function ask() {
  try {
    latest = await data.getSovereignty();
    failed = false;
  } catch {
    failed = true;
  }
}

/** The facts as last asked, and whether the last asking failed. */
export const live = {
  get facts() {
    return latest;
  },
  get failed() {
    return failed;
  },
};

function start() {
  void ask();
  beat = setInterval(() => void ask(), EVERY_MS);
}

function stop() {
  clearInterval(beat);
  beat = undefined;
}

function follow() {
  if (document.hidden) stop();
  else if (beat === undefined) start();
}

/** Keeps the facts current until the returned stop is called. */
export function watchSovereignty(): () => void {
  watchers += 1;
  if (watchers === 1) {
    document.addEventListener('visibilitychange', follow);
    follow();
  }
  return () => {
    watchers -= 1;
    if (watchers === 0) {
      document.removeEventListener('visibilitychange', follow);
      stop();
    }
  };
}

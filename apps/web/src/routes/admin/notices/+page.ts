import { data } from '$lib/data';
import type { PageLoad } from './$types';

// The page draws at once and the list follows: skeleton rows meanwhile (web-screens.md). The page
// shows a refusal itself; the catch only keeps it from counting as unhandled before it's drawn.
export const load: PageLoad = ({ fetch }) => {
  const notices = data.listNotices(fetch);
  notices.catch(() => {});
  return { notices };
};

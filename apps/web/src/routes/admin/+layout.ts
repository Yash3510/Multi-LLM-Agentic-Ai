import { redirect } from '@sveltejs/kit';
import { data } from '$lib/data';
import { mayOpenAdmin } from './access';
import type { LayoutLoad } from './$types';

// The admin pages are for admins; a Skill Approver opens the Skills pages alone (the owner's
// decision of 2026-12-18). Anyone else goes home (admin F1). Reading the route makes this run again
// on every move within the admin pages. It runs in the browser, so the backend must refuse the same
// people itself.
export const load: LayoutLoad = async ({ parent, route, fetch }) => {
  const { user } = await parent();
  const roles = user && user.role !== 'admin' ? await data.myAccessRoles(fetch) : [];
  if (!mayOpenAdmin(route.id, user?.role, roles)) redirect(307, '/');
};

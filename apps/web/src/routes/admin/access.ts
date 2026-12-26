// Who may open which admin page (web-screens.md, Admin; the owner's decision of 2026-12-18): an
// Admin every one, a Skill Approver the Skills pages alone. This runs in the browser on the roles
// the data source gives, so it is no security boundary: the backend must refuse the same people.
import type { AccessRole, User } from '$lib/data';

const SKILLS = '/admin/skills';

export const mayOpenAdmin = (
  route: string | null,
  role: User['role'] | undefined,
  roles: AccessRole[],
): boolean =>
  role === 'admin' ||
  (roles.includes('skill-approver') && (route === SKILLS || !!route?.startsWith(`${SKILLS}/`)));

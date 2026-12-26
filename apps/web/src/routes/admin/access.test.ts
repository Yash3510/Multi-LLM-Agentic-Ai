import { describe, expect, it } from 'vitest';
import { mayOpenAdmin } from './access';

// Every admin page there is, from the route files, and the Skills pages even before they exist.
const PAGES = [
  ...new Set([
    ...Object.keys(import.meta.glob('/src/routes/admin/**/+page.{svelte,ts}')).map((file) =>
      file.replace('/src/routes', '').replace(/\/\+page\.(svelte|ts)$/, ''),
    ),
    '/admin/skills',
    '/admin/skills/[skillId]',
  ]),
];
const SKILLS = ['/admin/skills', '/admin/skills/[skillId]'];

describe('who may open an admin page', () => {
  it('finds the admin pages', () => {
    expect(PAGES).toEqual(expect.arrayContaining(['/admin', '/admin/users/[tab]', ...SKILLS]));
  });

  it('lets a Skill Approver open the Skills pages, and no other admin page', () => {
    for (const page of PAGES) {
      expect(mayOpenAdmin(page, 'user', ['author', 'skill-approver']), page).toBe(
        SKILLS.includes(page),
      );
    }
  });

  it('lets an Admin open every admin page', () => {
    for (const page of PAGES) expect(mayOpenAdmin(page, 'admin', ['admin']), page).toBe(true);
  });

  it('lets a person with neither role open none, nor anyone signed out', () => {
    for (const page of PAGES) {
      expect(mayOpenAdmin(page, 'user', ['author', 'pack-approver']), page).toBe(false);
      expect(mayOpenAdmin(page, 'pending', []), page).toBe(false);
      expect(mayOpenAdmin(page, undefined, []), page).toBe(false);
    }
  });

  it("doesn't take a path that only starts like the Skills pages", () => {
    expect(mayOpenAdmin('/admin/skillset', 'user', ['skill-approver'])).toBe(false);
    expect(mayOpenAdmin(null, 'user', ['skill-approver'])).toBe(false);
  });
});

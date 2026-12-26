// What the Skills pages say about a skill (web-screens.md, /admin/skills), in plain words.
import type { InstalledSkill, SkillPermissions, SkillScope } from '$lib/data';
import { MISSING } from '$lib/ui/format';

export const SOURCES: Record<InstalledSkill['source'], string> = {
  'built-in': 'Built-in',
  pack: 'Pack',
  organisation: 'Organisation',
  'third-party': 'Third-party',
};

/** The packs it needs, the scripts it runs and the hosts it reaches, or that it only instructs. */
export function mayDo({ packs, scripts, network }: SkillPermissions): string {
  const parts = [
    packs.length ? `Needs ${packs.map((one) => `${one.title} (tier ${one.tier})`).join(', ')}` : '',
    scripts.length === 1 ? 'Runs a script' : scripts.length ? `Runs ${scripts.length} scripts` : '',
    network.length ? `Reaches ${network.join(', ')}` : '',
  ].filter(Boolean);
  return parts.length ? parts.join(' · ') : 'Instructions only';
}

export const approvedFor = (scope: SkillScope | undefined): string =>
  scope === 'organisation' ? 'The organisation' : scope?.length ? scope.join(', ') : MISSING;

/** A draft also says how many approvals it still needs (§7.27: two for the riskier skills). */
export function statusOf(
  skill: Pick<InstalledSkill, 'status' | 'approversNeeded' | 'approvers'>,
): string {
  if (skill.status !== 'draft') return skill.status === 'approved' ? 'Approved' : 'Disabled';
  if (skill.approversNeeded === 1) return 'Draft';
  return skill.approvers.length ? 'Draft · needs a second approver' : 'Draft · needs two approvers';
}

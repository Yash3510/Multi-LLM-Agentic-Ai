// What the Skills pages say about a skill (web-screens.md, /admin/skills), in plain words.
import type { InstalledSkill, SkillPermissions, SkillScope } from '$lib/data';
import { MISSING } from '$lib/ui/format';

export const SOURCES: Record<InstalledSkill['source'], string> = {
  'built-in': 'Built-in',
  pack: 'Pack',
  organisation: 'Organisation',
  'third-party': 'Third-party',
};

/** The packs it needs, what it reads, calls, runs and reaches, or that it only instructs. */
export function mayDo({ documents, tools, packs, scripts, network }: SkillPermissions): string {
  const parts = [
    packs.length ? `Needs ${packs.map((one) => `${one.title} (tier ${one.tier})`).join(', ')}` : '',
    documents ? 'Reads documents its user can open' : '',
    tools.length ? `Uses the ${tools.length === 1 ? 'tool' : 'tools'} ${tools.join(', ')}` : '',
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

/** A SKILL.md's front matter, if it has any, and the instructions after it. */
export function partsOf(file: string): { front: string; instructions: string } {
  const front = /^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)/.exec(file)?.[0] ?? '';
  return { front, instructions: file.slice(front.length) };
}

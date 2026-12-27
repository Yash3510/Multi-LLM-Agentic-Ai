import { describe, expect, it } from 'vitest';
import { approvedFor, mayDo, partsOf, statusOf } from './words';

describe('what the Skills pages say about a skill', () => {
  it('says what a skill may do in plain words', () => {
    const nothing = { documents: false, tools: [], packs: [], scripts: [], network: [] };
    expect(mayDo(nothing)).toBe('Instructions only');
    expect(
      mayDo({
        documents: true,
        tools: ['sheets.read', 'deliver.xlsx'],
        packs: [{ id: 'core', title: 'Core', tier: 1 }],
        scripts: ['scripts/a.py', 'scripts/b.py'],
        network: ['data.example.org', 'files.example.org'],
      }),
    ).toBe(
      'Needs Core (tier 1) · Reads documents its user can open · Uses the tools sheets.read, deliver.xlsx · Runs 2 scripts · Reaches data.example.org, files.example.org',
    );
    expect(mayDo({ ...nothing, tools: ['sheets.read'], scripts: ['scripts/a.py'] })).toBe(
      'Uses the tool sheets.read · Runs a script',
    );
  });

  it('names whom a skill is approved for, or a dash before anyone has', () => {
    expect(approvedFor('organisation')).toBe('The organisation');
    expect(approvedFor(['Analysts', 'Authors'])).toBe('Analysts, Authors');
    expect(approvedFor(undefined)).toBe('—');
  });

  it('says how far a draft has come', () => {
    type Progress = Parameters<typeof statusOf>[0];
    const skill = (more: Partial<Progress>): Progress => ({
      status: 'draft',
      approversNeeded: 1,
      approvers: [],
      ...more,
    });
    expect(statusOf(skill({ status: 'approved' }))).toBe('Approved');
    expect(statusOf(skill({ status: 'disabled' }))).toBe('Disabled');
    expect(statusOf(skill({}))).toBe('Draft');
    expect(statusOf(skill({ approversNeeded: 2 }))).toBe('Draft · needs two approvers');
    expect(statusOf(skill({ approversNeeded: 2, approvers: ['Asha Rao'] }))).toBe(
      'Draft · needs a second approver',
    );
  });

  it("tells a file's front matter from its instructions, and leaves nothing out", () => {
    expect(partsOf('---\nname: A\n---\n# A\n\nDo it.\n\n---\n\nThen stop.')).toEqual({
      front: '---\nname: A\n---\n',
      instructions: '# A\n\nDo it.\n\n---\n\nThen stop.',
    });
    expect(partsOf('# A\n---\nDo it.')).toEqual({ front: '', instructions: '# A\n---\nDo it.' });
  });
});

import { createHash } from 'node:crypto';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { FieldError } from './errors';
import { createFakeSource } from './fake';
import { deriveRun } from './stages';
import type {
  AccessRole,
  CollectionView,
  DataSource,
  Notice,
  RunEvent,
  SkillInstallStep,
} from './types';

const collect = async <T>(events: AsyncIterable<T>) => {
  const seen: T[] = [];
  for await (const event of events) seen.push(event);
  return seen;
};

/** Follows a run up to its sign-off request, as the chat does before the person decides. */
const toSignOff = async (events: AsyncIterable<RunEvent>) => {
  const seen: RunEvent[] = [];
  for await (const event of events) {
    seen.push(event);
    if (event.type === 'sign-off') break;
  }
  return seen;
};

/** The sequence numbers a run's events should carry: one after another, from `first`. */
const numbered = (events: RunEvent[], first = 1) => events.map((_, index) => index + first);

afterEach(() => {
  vi.useRealTimers();
});

describe('fake source', () => {
  it('lists chats newest first and finds one by id', async () => {
    const source = createFakeSource({ pace: 0 });
    const chats = await source.listChats();
    expect(chats.map((chat) => chat.updated.getTime())).toEqual(
      [...chats].map((chat) => chat.updated.getTime()).sort((a, b) => b - a),
    );
    expect((await source.getChat(chats[0].id))?.messages.length).toBeGreaterThan(0);
    expect(await source.getChat('nope')).toBeUndefined();
  });

  it('streams a run through the chain in time order to the sign-off, numbered from 1', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0142', 'Is R2 within the limit?');
    const events = await toSignOff(source.followRun(id, 0));
    expect(events.map((event) => event.seq)).toEqual(numbered(events));
    const times = events.map((event) => event.at);
    expect(times).toEqual([...times].sort((a, b) => a - b));
    const stages = events.flatMap((event) => (event.type === 'status' ? [event.stage] : []));
    for (const role of ['planner', 'reader', 'analyst', 'author', 'challenger', 'sign-off'])
      expect(stages).toContain(role);
    expect(events.some((event) => event.type === 'delta')).toBe(true);
    expect(events.some((event) => event.type === 'tool')).toBe(true);
    expect(events.some((event) => event.type === 'source')).toBe(true);
    expect(events.at(-1)?.type).toBe('sign-off');
  });

  it('finishes with the decision in the signed-in name, the receipt and done', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0142', 'Is R2 within the limit?');
    const asked = await toSignOff(source.followRun(id, 0));
    await source.decide(id, 'released');
    const rest = await collect(source.followRun(id, asked.length));
    expect(rest.map((event) => event.type)).toEqual(['decision', 'receipt', 'done']);
    expect(rest[0]).toMatchObject({ outcome: 'released', by: 'Asha Rao' });
    expect(rest.map((event) => event.seq)).toEqual(numbered(rest, asked.length + 1));
    expect(await source.getRun(id)).toMatchObject({ id, chatId: 'c-0142', finished: true });
    // Nothing is released by any other path: a run no longer waiting can't be decided again.
    await expect(source.decide(id, 'released')).rejects.toThrow();
  });

  it('follows after a given event, with nothing missed or repeated', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0142', 'Is R2 within the limit?');
    const all = await toSignOff(source.followRun(id, 0));
    expect(await toSignOff(source.followRun(id, 5))).toEqual(all.slice(5));
    expect(await toSignOff(source.followRun(id, -1))).toEqual(all);
  });

  it('cancels a live run with stopped, and nothing comes after it', async () => {
    vi.useFakeTimers();
    const source = createFakeSource({ pace: 1 });
    const id = await source.ask('c-0142', 'Is R2 within the limit?');
    await vi.advanceTimersByTimeAsync(2_000);
    await source.cancelRun(id);
    await vi.advanceTimersByTimeAsync(60_000);
    const events = await collect(source.followRun(id, 0));
    expect(events.length).toBeGreaterThan(1);
    expect(events.at(-1)?.type).toBe('stopped');
    expect(events.some((event) => event.type === 'sign-off')).toBe(false);
    expect((await source.getRun(id))?.finished).toBe(true);
  });

  it('stops following when the reader aborts, while the run carries on', async () => {
    vi.useFakeTimers();
    const source = createFakeSource({ pace: 1 });
    const id = await source.ask('c-0142', 'Is R2 within the limit?');
    const controller = new AbortController();
    const seen: RunEvent[] = [];
    const following = (async () => {
      for await (const event of source.followRun(id, 0, controller.signal)) {
        seen.push(event);
        if (seen.length === 3) controller.abort();
      }
    })();
    await vi.advanceTimersByTimeAsync(60_000);
    await following;
    expect(seen).toHaveLength(3);
    expect((await source.getRun(id))?.events.at(-1)?.type).toBe('sign-off');
  });

  it('replays the run the Challenger sends back, and the run that fails', async () => {
    const source = createFakeSource({ pace: 0 });
    const replanned = await toSignOff(
      source.followRun(await source.ask('c-0142', 'Is the ratio rounded?'), 0),
    );
    expect(replanned.some((event) => event.type === 'status' && event.stage === 'replan')).toBe(
      true,
    );
    const failing = await collect(
      source.followRun(await source.ask('c-0142', 'Is the server down?'), 0),
    );
    expect(failing.at(-1)?.type).toBe('error');
  });

  it("finds the stored chats' runs by id, finished, with their messages' events", async () => {
    const source = createFakeSource({ pace: 0 });
    for (const key of ['demo', '0142']) {
      const chat = await source.getChat(`c-${key}`);
      const answer = chat?.messages.find((message) => message.role === 'response');
      expect(answer?.runId).toBe(`run-${key}`);
      const run = await source.getRun(`run-${key}`);
      expect(run).toMatchObject({ chatId: `c-${key}`, finished: true, events: answer?.events });
      expect(run?.events.map((event) => event.seq)).toEqual(numbered(run?.events ?? []));
    }
    expect(await source.getRun('nope')).toBeUndefined();
    // Following a run that doesn't exist fails, so a watcher doesn't wait for it forever.
    await expect(collect(source.followRun('nope', 0))).rejects.toThrow();
  });

  it("gives the stored run's evidence, read into numbered observations", async () => {
    const source = createFakeSource({ pace: 0 });
    const run = await source.getRun('run-0142');
    const read = run?.events.flatMap((event) =>
      event.type === 'source' && event.source.evidenceId ? [event.source.evidenceId] : [],
    );
    expect(read).toEqual(['ev-0142-2']);
    const evidence = await source.getEvidence('ev-0142-2');
    expect(evidence).toMatchObject({ name: 'CASE-0142 second batch report', kind: 'Batch report' });
    expect(evidence?.pages).toHaveLength(2);
    expect(
      evidence?.observations.map((one) => [one.index, one.page, one.label, one.value, one.unit]),
    ).toEqual([
      [1, 1, 'Batch', 'Second', undefined],
      [2, 1, 'Ratio', '82.5', '%'],
      [3, 1, 'Duration', '42', 's'],
      [4, 2, 'Temperature', '21', '°C'],
      [5, 2, 'Checked on', '8 Oct 2026', undefined],
    ]);
    expect(
      evidence?.observations.filter((one) => one.confidence < 1).map((one) => one.label),
    ).toEqual(['Ratio', 'Temperature']);
    expect(await source.getEvidence('nope')).toBeUndefined();
  });

  it('records who verified an observation and when, keeping the first record', async () => {
    const source = createFakeSource({ pace: 0 });
    const before = await source.getEvidence('ev-0142-2');
    expect(before?.observations.map((one) => one.verified?.by)).toEqual([
      'Asha Rao',
      undefined,
      undefined,
      undefined,
      undefined,
    ]);
    const verified = await source.verifyObservation('ev-0142-2', 'ob-2');
    expect(verified.verified?.by).toBe('Asha Rao');
    expect(Number.isNaN(Date.parse(verified.verified?.at ?? ''))).toBe(false);
    expect((await source.verifyObservation('ev-0142-2', 'ob-2')).verified).toEqual(
      verified.verified,
    );
    const after = await source.getEvidence('ev-0142-2');
    expect(after?.observations[1]?.verified).toEqual(verified.verified);
    await expect(source.verifyObservation('ev-0142-2', 'nope')).rejects.toThrow();
    await expect(source.verifyObservation('nope', 'ob-1')).rejects.toThrow();
  });

  it("gives the stored run's assessment, verdict by verdict, and none for a run whose Analyst failed", async () => {
    const source = createFakeSource({ pace: 0 });
    const assessment = await source.getAssessment('run-0142');
    expect(assessment?.pack).toMatchObject({ name: 'Core', version: '1.0.0' });
    expect(assessment?.verdicts.map((one) => [one.rule, one.parameter, one.verdict])).toEqual([
      ['R2', 'Ratio', 'PASS'],
      ['R3', 'Duration', 'REVIEW'],
      ['R4', 'Temperature', 'PASS'],
      ['R5', 'Checked on', 'PASS'],
      ['R6', 'Signature', 'NO DATA'],
    ]);
    expect(assessment?.verdicts[0]).toMatchObject({
      value: '82.5',
      unit: '%',
      observation: { evidenceId: 'ev-0142-2', index: 2 },
      clause: '2.1',
      limits: 'Up to 85 %',
    });
    expect(assessment?.verdicts[4]?.value).toBeUndefined();
    const failed = await source.ask('c-0142', 'Is the server down?');
    await collect(source.followRun(failed, 0));
    expect(await source.getAssessment(failed)).toBeUndefined();
  });

  it('gives every run its assessment once its Analyst is done, under the pack it was asked under', async () => {
    const source = createFakeSource({ pace: 0 });
    const stored = await source.getAssessment('run-0142');
    // The other stored run was asked under Core too, and no authority rule routed it.
    expect(await source.getAssessment('run-demo')).toEqual({
      runId: 'run-demo',
      pack: stored?.pack,
      verdicts: stored?.verdicts,
      calculations: stored?.calculations,
    });
    await source.setPackActive('batch-checks', true);
    await source.setWorkingPack('batch-checks');
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    await toSignOff(source.followRun(id, 0));
    await source.setWorkingPack('core');
    // It reads what the stored run read, so the same verdicts; no authority rule routed it.
    expect(await source.getAssessment(id)).toEqual({
      runId: id,
      pack: {
        name: 'Batch checks',
        version: '0.3.0',
        hash: (await source.getPack('batch-checks'))?.hash,
      },
      verdicts: stored?.verdicts,
      calculations: stored?.calculations,
    });
  });

  it("carries the authority result on a run's assessment when its gate has one", async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is the batch size within the limit?');
    await toSignOff(source.followRun(id, 0));
    expect((await source.getAssessment(id))?.authority).toMatchObject({
      rule: 'R7',
      clause: '7.2',
      role: 'Approver',
    });
  });

  it("gives the stored run's calculations, with units, and its authority result", async () => {
    const source = createFakeSource({ pace: 0 });
    const assessment = await source.getAssessment('run-0142');
    expect(assessment?.calculations?.map((one) => [one.name, one.output])).toEqual([
      ['Margin to the limit', { value: '2.5', unit: '%' }],
      ['Duration in minutes', { value: '0.7', unit: 'min' }],
    ]);
    expect(assessment?.calculations?.[1]?.steps).toEqual([
      'minutes = duration ÷ 60 s/min',
      'minutes = 42 s ÷ 60 s/min',
      'minutes = 0.7 min',
    ]);
    expect(assessment?.authority).toMatchObject({
      rule: 'R7',
      row: 'Up to 10,000 units: Approver',
      clause: '7.2',
      role: 'Approver',
    });
  });

  it("lists its cases, newest activity first, in the pack's word for them", async () => {
    const source = createFakeSource({ pace: 0 });
    const list = await source.listCases();
    expect(list.subject).toEqual({ one: 'Case', many: 'Cases' });
    expect(list.cases.map((one) => [one.identifier, one.verdict, one.awaiting])).toEqual([
      ['CASE-0143', undefined, true],
      ['CASE-0142', 'REVIEW', false],
      ['CASE-0141', 'PASS', false],
    ]);
    expect(list.cases[1]).toMatchObject({
      type: 'Batch',
      pack: { name: 'Core', version: '1.0.0' },
    });
  });

  it('gives a case with its timeline newest first, its evidence and runs, and none for an unknown id', async () => {
    const source = createFakeSource({ pace: 0 });
    const found = await source.getCase('case-0142');
    expect(found).toMatchObject({ identifier: 'CASE-0142', type: 'Batch', pack: { name: 'Core' } });
    expect(found?.timeline.map((one) => one.kind)).toEqual([
      'approval',
      'verdict',
      'run',
      'evidence',
    ]);
    const times = found?.timeline.map((one) => Date.parse(one.at)) ?? [];
    expect(times).toEqual([...times].sort((a, b) => b - a));
    expect(found?.evidence).toEqual([
      {
        id: 'ev-0142-2',
        name: 'CASE-0142 second batch report',
        kind: 'Batch report',
        pages: 2,
        observations: 5,
      },
    ]);
    expect(found?.runs.map((one) => [one.id, one.outcome])).toEqual([['run-0142', 'released']]);
    expect(await source.getCase('case-0141')).toMatchObject({
      identifier: 'CASE-0141',
      evidence: [],
      runs: [],
    });
    expect(await source.getCase('nope')).toBeUndefined();
  });

  it("gives CASE-0142's observations with the rule and verdict on each, and its deliverables", async () => {
    const source = createFakeSource({ pace: 0 });
    const found = await source.getCase('case-0142');
    expect(
      found?.observations.map((one) => [one.index, one.parameter, one.rule, one.verdict]),
    ).toEqual([
      [1, 'Batch', undefined, undefined],
      [2, 'Ratio', 'R2', 'PASS'],
      [3, 'Duration', 'R3', 'REVIEW'],
      [4, 'Temperature', 'R4', 'PASS'],
      [5, 'Checked on', 'R5', 'PASS'],
    ]);
    expect(found?.observations[1]).toMatchObject({
      evidenceId: 'ev-0142-2',
      value: '82.5',
      unit: '%',
    });
    expect(found?.deliverables.map((one) => one.name)).toEqual(['CASE-0142 answer.docx']);
    expect((await source.getCase('case-0141'))?.observations).toEqual([]);
  });

  it('reports nothing leaving: no external connections, the canary blocked, every surface passing', async () => {
    const source = createFakeSource({ pace: 0 });
    const state = await source.getSovereignty();
    expect(state).toMatchObject({
      external: 0,
      canary: { result: 'blocked' },
      defaultDeny: true,
      connectors: [],
    });
    expect(state.audit.map((one) => one.verdict)).toEqual(['PASS', 'PASS', 'PASS', 'PASS']);
    expect(Number.isNaN(Date.parse(state.sampledAt ?? ''))).toBe(false);
  });

  it('lists its packs, activates a ready one with its ledger entry, and refuses an untrusted one', async () => {
    const source = createFakeSource({ pace: 0 });
    const packs = await source.listPacks();
    expect(packs.map((one) => [one.id, one.active])).toEqual([
      ['core', true],
      ['batch-checks', false],
      ['document-checks', false],
      ['dimension-checks', false],
    ]);
    const done = await source.setPackActive('batch-checks', true);
    expect(done.pack.active).toBe(true);
    expect(done.ledger).toBe(1043);
    expect((await source.listPacks())[1]?.active).toBe(true);
    await expect(source.setPackActive('document-checks', true)).rejects.toThrow(/approver/);
    await expect(source.setPackActive('dimension-checks', true)).rejects.toThrow(/T3/);
    await expect(source.setPackActive('nope', true)).rejects.toThrow();
  });

  it('switches the working pack, the case list taking its word, and refuses an inactive pack', async () => {
    const source = createFakeSource({ pace: 0 });
    expect((await source.getWorkingPack()).id).toBe('core');
    expect((await source.listCases()).subject).toEqual({ one: 'Case', many: 'Cases' });
    await expect(source.setWorkingPack('batch-checks')).rejects.toThrow(/not active/);
    await source.setPackActive('batch-checks', true);
    const chosen = await source.setWorkingPack('batch-checks');
    expect(chosen.vocabulary.subject).toEqual({ one: 'Batch', many: 'Batches' });
    expect((await source.getWorkingPack()).id).toBe('batch-checks');
    expect((await source.listCases()).subject).toEqual({ one: 'Batch', many: 'Batches' });
  });

  it("gives Core's detail: the stored run's rules, its calculators, tests and versions", async () => {
    const source = createFakeSource({ pace: 0 });
    const core = await source.getPack('core');
    expect(core).toMatchObject({ title: 'Core', locales: ['en', 'hi'], profile: 'Small' });
    expect(core?.rules.map((one) => one.id)).toEqual(['R2', 'R3', 'R4', 'R5', 'R6']);
    expect(core?.rules[0]).toMatchObject({
      parameter: 'Ratio',
      limits: 'Up to 85 %',
      clause: '2.1',
    });
    expect(core?.calculators.map((one) => one.name)).toEqual([
      'Margin to the limit',
      'Duration in minutes',
    ]);
    expect(core?.versions.map((one) => one.version)).toEqual(['1.0.0', '0.9.0']);
    expect(core?.hash).toBe(core?.versions[0]?.hash);
    expect((await source.getPack('document-checks'))?.calculators).toEqual([]);
    expect(await source.getPack('nope')).toBeUndefined();
  });

  it('keeps what was read when an observation is corrected, and refuses a wrong correction', async () => {
    const source = createFakeSource({ pace: 0 });
    const refusal = (id: string, value: string, unit?: string) =>
      source.correctObservation('ev-0142-2', id, value, unit).catch((error: unknown) => error);
    expect(await refusal('ob-3', ' ', 's')).toBeInstanceOf(FieldError);
    expect(await refusal('ob-3', ' ', 's')).toMatchObject({ field: 'value' });
    expect(await refusal('ob-3', 'soon', 's')).toMatchObject({ field: 'value' });
    expect(await refusal('ob-3', '45', 'kg')).toMatchObject({ field: 'unit' });
    expect(await refusal('ob-5', '9 Oct 2026', 's')).toMatchObject({ field: 'unit' });
    const corrected = await source.correctObservation('ev-0142-2', 'ob-3', '45', 's');
    expect(corrected).toMatchObject({
      value: '45',
      unit: 's',
      units: ['ms', 's', 'min', 'h'],
      read: { value: '42', unit: 's' },
      verified: { by: 'Asha Rao' },
    });
    expect((await source.getEvidence('ev-0142-2'))?.observations[2]).toEqual(corrected);
    await expect(source.correctObservation('ev-0142-2', 'ob-3', '46', 's')).rejects.toThrow();
    expect(await source.correctObservation('ev-0142-2', 'ob-5', '9 Oct 2026')).toMatchObject({
      value: '9 Oct 2026',
      read: { value: '8 Oct 2026' },
    });
  });

  it("gives the receipt the sealed record and the run's own working time", async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is R2 within the limit?');
    await toSignOff(source.followRun(id, 0));
    await source.decide(id, 'released');
    const asked = await collect(source.followRun(id, 0));
    const stored = (await source.getRun('run-0142'))?.events ?? [];
    for (const events of [asked, stored]) {
      const receipt = events.findLast((event) => event.type === 'receipt')?.receipt;
      expect(receipt).toMatchObject({
        classification: 'Internal',
        pack: { name: 'Core', version: '1.0.0' },
        skills: [],
        ledger: 1042,
        deliverables: [{ name: 'CASE-0142 answer.docx', kind: 'docx', state: 'ready' }],
      });
      expect(receipt?.routing?.map((row) => row.role)).toEqual([
        'planner',
        'reader',
        'analyst',
        'author',
        'challenger',
      ]);
      expect(receipt?.seconds).toBe(deriveRun(events, true, 0).workingMs / 1000);
    }
  });

  it('records the reason with a return, and refuses a blank one', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is R2 within the limit?');
    await toSignOff(source.followRun(id, 0));
    await expect(source.decide(id, 'withheld', '   ')).rejects.toThrow();
    await source.decide(id, 'withheld', 'Say how the ratio was rounded.');
    const events = await collect(source.followRun(id, 0));
    expect(events.find((event) => event.type === 'decision')).toMatchObject({
      outcome: 'withheld',
      by: 'Asha Rao',
      reason: 'Say how the ratio was rounded.',
    });
  });

  it('keeps a question asked in a chat with it, its answer as far as the run has got', async () => {
    const source = createFakeSource({ pace: 0 });
    const before = (await source.getChat('c-0143'))?.messages.length ?? 0;
    const id = await source.ask('c-0143', 'Is R2 within the limit?');
    await toSignOff(source.followRun(id, 0));
    const messages = (await source.getChat('c-0143'))?.messages ?? [];
    expect(messages).toHaveLength(before + 2);
    expect(messages.at(-2)).toMatchObject({ role: 'user', text: 'Is R2 within the limit?' });
    const answer = messages.at(-1);
    expect(answer).toMatchObject({ role: 'response', runId: id, finished: false });
    expect(answer?.events?.at(-1)?.type).toBe('sign-off');
    expect(answer?.text).toContain('82.5 %');
    // Another source keeps its own chats.
    const other = await createFakeSource({ pace: 0 }).getChat('c-0143');
    expect(other?.messages).toHaveLength(before);
  });
});

describe('fake workspace', () => {
  it('counts each workspace tab and lists models', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.workspaceCounts()).toEqual({ models: 0, prompts: 0, tools: 7 });
    expect(await source.listModels()).toEqual([]);
  });
});

describe('fake model editor data', () => {
  it('offers the base models, collections and tools the capture account has', async () => {
    const source = createFakeSource({ pace: 0 });
    expect((await source.listBaseModels()).map((model) => model.name)).toEqual([
      '4CE / TONY (Orchestrator)',
      'qwen/qwen3-vl-4b',
      'qwen/qwen3-1.7b',
    ]);
    expect((await source.listCollections()).collections).toHaveLength(2);
    expect(await source.listTools()).toHaveLength(7);
  });

  it('saves a model into the list and its count', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.saveModel({ id: 'ratio-helper', name: 'Ratio Helper', base: 'qwen/qwen3-1.7b' });
    expect((await source.listModels()).map((model) => model.id)).toEqual(['ratio-helper']);
    expect((await source.workspaceCounts()).models).toBe(1);
    await expect(
      source.saveModel({ id: 'ratio-helper', name: 'Again', base: 'qwen/qwen3-1.7b' }),
    ).rejects.toThrow('ratio-helper');
  });
});

describe('fake prompts', () => {
  const draft = {
    name: 'Summarise',
    command: 'summarise',
    content: 'Summarise {{topic}}.',
    tags: [],
  };

  it('creates a prompt with a live first version, and counts it', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listPrompts()).toEqual([]);
    const made = await source.createPrompt(draft);
    expect(made).toMatchObject({ command: 'summarise', active: true, writable: true });
    expect((await source.workspaceCounts()).prompts).toBe(1);
    const [first] = await source.listVersions(made.id);
    expect(first).toMatchObject({
      content: 'Summarise {{topic}}.',
      id: made.liveVersion,
      message: 'Initial version',
    });
  });

  it('adds versions, moves the live one, and keeps the live one from deletion', async () => {
    const source = createFakeSource({ pace: 0 });
    const made = await source.createPrompt(draft);
    await source.addVersion(made.id, { content: 'Shorter.', message: 'Trim', live: false });
    const [newest, oldest] = await source.listVersions(made.id);
    expect(newest.message).toBe('Trim');
    expect((await source.getPrompt(made.id))?.content).toBe('Summarise {{topic}}.');
    await source.setLiveVersion(made.id, newest.id);
    expect((await source.getPrompt(made.id))?.content).toBe('Shorter.');
    await expect(source.deleteVersion(made.id, newest.id)).rejects.toThrow();
    await source.deleteVersion(made.id, oldest.id);
    expect(await source.listVersions(made.id)).toHaveLength(1);
  });

  it('switches a prompt off, renames it and deletes it', async () => {
    const source = createFakeSource({ pace: 0 });
    const made = await source.createPrompt(draft);
    await source.setPromptActive(made.id, false);
    await source.updatePrompt(made.id, { name: 'Brief', command: 'brief', tags: ['ops'] });
    expect(await source.getPrompt(made.id)).toMatchObject({ active: false, command: 'brief' });
    await source.deletePrompt(made.id);
    expect(await source.listPrompts()).toEqual([]);
  });
});

describe('fake tools', () => {
  it('lists the stand-in tools with version, description and owner', async () => {
    const [first] = await createFakeSource({ pace: 0 }).listTools();
    expect(first).toMatchObject({
      name: '4CE Sovereignty Check',
      version: '0.1.0',
      owner: { name: '4CE Administrator' },
      writable: true,
    });
  });

  it('creates, edits and deletes a tool, and refuses a taken id', async () => {
    const source = createFakeSource({ pace: 0 });
    const draft = {
      id: 'unit_convert',
      name: 'Unit Convert',
      description: 'Converts',
      content: 'class Tools: pass',
    };
    await source.createTool(draft);
    expect((await source.workspaceCounts()).tools).toBe(8);
    await expect(source.createTool(draft)).rejects.toThrow('unit_convert');
    await source.updateTool('unit_convert', { name: 'Units', description: 'D', content: 'x' });
    expect(await source.getTool('unit_convert')).toMatchObject({ name: 'Units', content: 'x' });
    await source.deleteTool('unit_convert');
    expect(await source.getTool('unit_convert')).toBeUndefined();
  });
});

describe('fake user settings', () => {
  it('starts empty and keeps what is saved, merged', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.getUserSettings()).toEqual({});
    await source.saveUserSettings({ system: 'Be brief.' });
    await source.saveUserSettings({ params: { temperature: 0.5 } });
    expect(await source.getUserSettings()).toEqual({
      system: 'Be brief.',
      params: { temperature: 0.5 },
    });
  });

  it('merges interface choices by key', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.saveUserSettings({ ui: { a: 1 } });
    await source.saveUserSettings({ ui: { b: 2 } });
    expect((await source.getUserSettings()).ui).toEqual({ a: 1, b: 2 });
  });

  it('sets and clears the status, and counts active people', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setStatus({ emoji: '🛠️', message: 'On site' });
    expect((await source.currentUser())?.status).toEqual({ emoji: '🛠️', message: 'On site' });
    await source.setStatus(undefined);
    expect((await source.currentUser())?.status).toBeUndefined();
    expect(await source.activeUsers()).toBe(1);
  });
});

describe('fake memories', () => {
  it('adds, updates, lists newest first, deletes and clears', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listMemories()).toEqual([]);
    const first = await source.addMemory({ content: 'Prefers metric units', type: 'user' });
    const second = await source.addMemory({
      content: 'Works on line 3',
      type: 'context',
      path: 'plant/line-3',
    });
    expect((await source.listMemories()).map((one) => one.id)).toEqual([second.id, first.id]);
    await source.updateMemory(first.id, { content: 'Prefers SI units', type: 'user' });
    const listed = await source.listMemories();
    expect(listed[0]).toMatchObject({ id: first.id, content: 'Prefers SI units' });
    await source.deleteMemory(second.id);
    expect(await source.listMemories()).toHaveLength(1);
    await source.clearMemories();
    expect(await source.listMemories()).toEqual([]);
  });
});

describe('fake chat data controls', () => {
  it('exports, imports, archives all and deletes all chats', async () => {
    const source = createFakeSource({ pace: 0 });
    const before = (await source.listChats()).length;
    const exported = await source.exportChats();
    expect(exported).toHaveLength(before);
    expect(exported[0].messages).toBeDefined();
    expect(await source.importChats([{ title: 'Imported run', messages: [] }])).toBe(1);
    expect((await source.listChats()).map((one) => one.title)).toContain('Imported run');
    await source.archiveAllChats();
    expect(await source.listChats()).toEqual([]);
    expect(await source.exportChats()).toHaveLength(before + 1);
    await source.deleteAllChats();
    expect(await source.exportChats()).toEqual([]);
  });
});

describe('fake usage', () => {
  it('reports totals, a year and a half of days, weekly and running totals', async () => {
    const usage = await createFakeSource({ pace: 0 }).getUsage();
    expect(usage.totals).toMatchObject({ lifetimeTokens: 50_200, userMessages: 6, totalChats: 6 });
    expect(usage.daily.length).toBeGreaterThanOrEqual(540);
    const messages = usage.daily.reduce((sum, day) => sum + day.messages, 0);
    expect(messages).toBe(usage.totals.messages);
    expect(new Date(`${usage.weekly[0].date}T00:00:00Z`).getUTCDay()).toBe(1);
    expect(usage.cumulative.at(-1)?.messages).toBe(messages);
    expect(usage.topModels[0]).toMatchObject({ id: '4ce-tony', messages: 6 });
  });
});

describe('fake archived chats', () => {
  it('lists, unarchives one or all, and deletes one', async () => {
    const source = createFakeSource({ pace: 0 });
    const before = await source.listChats();
    await source.archiveAllChats();
    expect((await source.listArchivedChats()).map((one) => one.id).sort()).toEqual(
      before.map((one) => one.id).sort(),
    );
    await source.unarchiveChat(before[0].id);
    expect((await source.listChats()).map((one) => one.id)).toEqual([before[0].id]);
    await source.deleteChat(before[1].id);
    expect(await source.getChat(before[1].id)).toBeUndefined();
    await source.unarchiveAllChats();
    expect(await source.listArchivedChats()).toEqual([]);
    expect(await source.listChats()).toHaveLength(before.length - 1);
  });
});

describe('fake profile and password', () => {
  it("starts from the person's name, saves the profile and renames them", async () => {
    const source = createFakeSource({ pace: 0 });
    const user = await source.currentUser();
    const profile = await source.getProfile();
    expect(profile).toMatchObject({ name: user?.name, avatar: { kind: 'default' }, variables: {} });
    await source.saveProfile({
      ...profile,
      name: 'Asha Rao',
      gender: 'custom:non-binary',
      variables: { plant_code: 'P3' },
    });
    expect(await source.getProfile()).toMatchObject({
      name: 'Asha Rao',
      gender: 'custom:non-binary',
      variables: { plant_code: 'P3' },
    });
    expect((await source.currentUser())?.name).toBe('Asha Rao');
  });

  it('changes the password only with the current one given', async () => {
    const source = createFakeSource({ pace: 0 });
    await expect(source.changePassword('', 'new-secret')).rejects.toThrow();
    await expect(source.changePassword('old-secret', 'new-secret')).resolves.toBeUndefined();
  });
});

describe('fake admin people', () => {
  it('lists people, adds, edits, deletes and restores, writing a ledger entry each time', async () => {
    const source = createFakeSource({ pace: 0 });
    const people = await source.listUsers();
    expect(people[0]).toMatchObject({ role: 'admin' });
    expect(people[0].created).toBeInstanceOf(Date);

    const added = await source.addUser({
      name: 'Ravi Kumar',
      email: 'ravi@plant.test',
      password: 'demo-only-2',
      role: 'user',
    });
    expect(added).not.toHaveProperty('password');
    await expect(
      source.addUser({ name: 'Again', email: 'RAVI@plant.test', password: 'x', role: 'user' }),
    ).rejects.toThrow(/already/);

    await source.updateUser(added.id, { name: 'Ravi K', email: added.email, role: 'admin' });
    expect((await source.listUsers()).find((one) => one.id === added.id)?.role).toBe('admin');

    await source.deleteUser(added.id);
    expect((await source.listUsers()).some((one) => one.id === added.id)).toBe(false);
    await source.restoreUser(added.id);
    expect((await source.listUsers()).some((one) => one.id === added.id)).toBe(true);

    const ledger = await source.adminLedger();
    expect(ledger.map((entry) => entry.action)).toEqual([
      'user.restore',
      'user.delete',
      'user.update',
      'user.add',
    ]);
    expect(JSON.stringify(ledger)).not.toContain('demo-only-2');
  });
});

describe('fake access preview', () => {
  it('lists the models, collections and tools a person can reach', async () => {
    const source = createFakeSource({ pace: 0 });
    const preview = await source.previewAccess('u-admin');
    expect(preview.groups).toEqual([]);
    expect(preview.models.length).toBeGreaterThan(0);
    expect(preview.knowledge).toEqual(['Batch reports', 'Plant notes']);
    expect(preview.tools.length).toBe((await source.listTools()).length);
  });
});

describe('fake groups', () => {
  it('creates, edits, deletes and restores groups, sets members and default permissions', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listGroups()).toEqual([]);
    const group = await source.createGroup({
      name: 'Line 3',
      description: 'Night shift',
      share: 'members',
      permissions: {},
    });
    expect(group).toMatchObject({ name: 'Line 3', members: [] });
    await source.setGroupMember(group.id, 'u-admin', true);
    expect((await source.listGroups())[0].members).toEqual(['u-admin']);
    expect((await source.userGroups('u-admin')).map((one) => one.name)).toEqual(['Line 3']);
    await source.updateGroup(group.id, {
      name: 'Line 3A',
      description: '',
      share: 'anyone',
      permissions: { chat: { edit: false } },
    });
    expect((await source.listGroups())[0]).toMatchObject({ name: 'Line 3A', share: 'anyone' });
    await source.deleteGroup(group.id);
    expect(await source.listGroups()).toEqual([]);
    await source.restoreGroup(group.id);
    expect(await source.listGroups()).toHaveLength(1);

    expect(await source.getDefaultPermissions()).toEqual({});
    await source.saveDefaultPermissions({ features: { api_keys: true } });
    expect(await source.getDefaultPermissions()).toEqual({ features: { api_keys: true } });

    expect((await source.adminLedger()).map((entry) => entry.action)).toEqual([
      'permissions.defaults',
      'group.restore',
      'group.delete',
      'group.update',
      'group.member.add',
      'group.add',
    ]);
  });
});

describe('fake evaluations', () => {
  it('starts with no feedback, ranks models from seeded feedback, and deletes and restores', async () => {
    expect(await createFakeSource({ pace: 0 }).listFeedback()).toEqual([]);
    const source = createFakeSource({
      pace: 0,
      feedback: [
        {
          id: 'f1',
          userId: 'u-asha',
          userName: 'Asha Rao',
          modelId: '4ce-tony',
          siblings: ['qwen/qwen3-1.7b'],
          result: 1,
          tags: ['clear'],
          created: new Date(),
          updated: new Date(),
        },
      ],
    });
    const board = await source.leaderboard();
    const winner = board.find((entry) => entry.modelId === '4ce-tony');
    const loser = board.find((entry) => entry.modelId === 'qwen/qwen3-1.7b');
    expect(winner).toMatchObject({ won: 1, lost: 0, tags: [{ tag: 'clear', count: 1 }] });
    expect(loser).toMatchObject({ won: 0, lost: 1 });
    expect((winner?.rating ?? 0) > (loser?.rating ?? 0)).toBe(true);
    expect((await source.modelActivity('4ce-tony', 30)).reduce((n, day) => n + day.won, 0)).toBe(1);
    await source.deleteFeedback('f1');
    expect(await source.listFeedback()).toEqual([]);
    await source.restoreFeedback('f1');
    expect(await source.listFeedback()).toHaveLength(1);
    expect((await source.adminLedger())[0].action).toBe('feedback.restore');
  });
});

describe('fake functions', () => {
  it('lists the stand-in function and reads one by id', async () => {
    const source = createFakeSource({ pace: 0 });
    const [first] = await source.listFunctions();
    expect(first).toMatchObject({
      name: '4CE Orchestrator',
      type: 'pipe',
      version: '0.1.0',
      enabled: true,
    });
    expect((await source.getFunction(first.id))?.content).toContain('class Pipe');
    expect(await source.getFunction('missing')).toBeUndefined();
  });
});

describe('fake admin settings', () => {
  it('keeps each panel apart, merges saves, and logs them', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.getAdminSettings('general')).toEqual({});
    await source.saveAdminSettings('general', { ENABLE_CHANNELS: true });
    await source.saveAdminSettings('general', { ENABLE_NOTES: false });
    expect(await source.getAdminSettings('general')).toEqual({
      ENABLE_CHANNELS: true,
      ENABLE_NOTES: false,
    });
    expect(await source.getAdminSettings('authentication')).toEqual({});
    expect((await source.adminLedger())[0]).toMatchObject({ action: 'settings.general' });
  });
});

describe('fake admin data export and config import', () => {
  it('exports config, chats and users, imports config with the old one kept for undo, and logs each', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.saveAdminSettings('general', { ENABLE_CHANNELS: true });
    expect(JSON.parse((await source.exportAdminData('config')) ?? '')).toEqual({
      general: { ENABLE_CHANNELS: true },
    });
    expect(JSON.parse((await source.exportAdminData('chats')) ?? '[]').length).toBeGreaterThan(0);
    expect((await source.exportAdminData('users'))?.split('\n')[0]).toBe('id,name,email,role');
    expect(await source.exportAdminData('database')).toBeUndefined();
    const previous = await source.importAdminConfig({ general: { ENABLE_NOTES: false } });
    expect(await source.getAdminSettings('general')).toEqual({ ENABLE_NOTES: false });
    await source.importAdminConfig(previous);
    expect(await source.getAdminSettings('general')).toEqual({ ENABLE_CHANNELS: true });
    const actions = (await source.adminLedger()).map((entry) => entry.action);
    expect(actions.slice(0, 5)).toEqual([
      'config.import',
      'config.import',
      'export.users',
      'export.chats',
      'export.config',
    ]);
  });
});

describe('fake admin maintenance', () => {
  it('logs each maintenance task', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.adminMaintenance('reset-vectors');
    expect((await source.adminLedger())[0].action).toBe('maintenance.reset-vectors');
  });
});

describe('fake analytics', () => {
  it('summarises messages, tokens, chats and people per day, by model and by person', async () => {
    const analytics = await createFakeSource({ pace: 0 }).getAnalytics(7);
    expect(analytics.totals).toEqual({ messages: 3, tokens: 4400, chats: 2, users: 1 });
    expect(analytics.daily).toHaveLength(8);
    expect(analytics.daily.reduce((sum, day) => sum + day.messages, 0)).toBe(3);
    expect(analytics.models[0]).toMatchObject({ id: '4ce-tony', messages: 3, users: 1, chats: 2 });
    expect(analytics.users[0]).toMatchObject({
      name: '4CE Administrator',
      messages: 3,
      tokens: 4400,
    });
  });
});

describe('fake approvals', () => {
  it('lists a run at the gate as pending, asked for by its starter, until it is decided', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listApprovals()).toEqual({ approvals: [], roles: ['admin'] });
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    await toSignOff(source.followRun(id, 0));
    const { approvals } = await source.listApprovals();
    expect(approvals).toEqual([
      expect.objectContaining({
        runId: id,
        question: 'Is the ratio within the limit?',
        pack: { name: 'Core', version: '1.0.0' },
        gateRole: 'reviewer',
        requestedBy: 'Asha Rao',
        state: 'pending',
        forMe: false,
        mine: true,
      }),
    ]);
    expect(Date.parse(approvals[0].since)).not.toBeNaN();
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'reviewer']);
    expect((await source.listApprovals()).approvals[0].forMe).toBe(true);
    await source.decide(id, 'released');
    expect((await source.listApprovals()).approvals).toEqual([]);
  });

  it('names the pack each run was asked under, with its role names, after the working pack changes too', async () => {
    const source = createFakeSource({ pace: 0 });
    const core = await source.ask('c-0143', 'Is the ratio within the limit?');
    await toSignOff(source.followRun(core, 0));
    await source.setPackActive('batch-checks', true);
    await source.setWorkingPack('batch-checks');
    const batch = await source.ask('c-0143', 'Is the ratio within the limit?');
    await toSignOff(source.followRun(batch, 0));
    await source.setWorkingPack('core');
    const { approvals } = await source.listApprovals();
    expect(approvals.map(({ runId, pack }) => ({ runId, pack }))).toEqual([
      { runId: core, pack: { name: 'Core', version: '1.0.0' } },
      {
        runId: batch,
        pack: { name: 'Batch checks', version: '0.3.0', roles: { reviewer: 'Release reviewer' } },
      },
    ]);
  });
});

describe('fake maker-checker', () => {
  const lastGate = (events: RunEvent[]) => {
    const last = events.at(-1);
    return last?.type === 'sign-off' ? last.request.gate : undefined;
  };

  it("under a tier-2 pack, refuses the starter's approval and keeps it out of their queue", async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setPackActive('batch-checks', true);
    await source.setWorkingPack('batch-checks');
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'reviewer']);
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    expect(lastGate(await toSignOff(source.followRun(id, 0)))).toEqual({
      role: 'reviewer',
      startedBy: { id: 'u-asha', name: 'Asha Rao' },
      makerChecker: true,
      pack: { name: 'Batch checks', version: '0.3.0', roles: { reviewer: 'Release reviewer' } },
    });
    expect((await source.listApprovals()).approvals[0]).toMatchObject({ forMe: false, mine: true });
    await expect(source.decide(id, 'released')).rejects.toThrow(
      'You started this run, so someone else must approve it.',
    );
    await expect(source.decide(id, 'withheld', 'Not yet.')).resolves.toBeUndefined();
  });

  it("keeps the starter refused when they sign in again, and a second person's approval releases", async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setPackActive('batch-checks', true);
    await source.setWorkingPack('batch-checks');
    await source.setAccessRoles('u-admin', ['admin', 'reviewer']);
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    const first = await toSignOff(source.followRun(id, 0));
    await source.signOut();
    await source.signIn('asha@example.org', 'x');
    await expect(source.decide(id, 'released')).rejects.toThrow(
      'You started this run, so someone else must approve it.',
    );
    await source.signOut();
    await source.signIn('admin@4ce.local', 'y');
    expect((await source.listApprovals()).approvals[0]).toMatchObject({
      runId: id,
      forMe: true,
      mine: false,
    });
    await source.decide(id, 'released');
    expect((await collect(source.followRun(id, first.length)))[0]).toMatchObject({
      type: 'decision',
      outcome: 'released',
      by: '4CE Administrator',
    });
  });

  it('under Core, the gate has no maker-checker and the starter may approve', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    expect(lastGate(await toSignOff(source.followRun(id, 0)))?.makerChecker).toBe(false);
    await expect(source.decide(id, 'released')).resolves.toBeUndefined();
  });
});

describe('fake two-person and authority', () => {
  const lastGate = (events: RunEvent[]) => {
    const last = events.at(-1);
    return last?.type === 'sign-off' ? last.request.gate : undefined;
  };

  it("holds the run after one approval, and releases it on a second person's", async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Does this need two people?');
    const first = await toSignOff(source.followRun(id, 0));
    expect(lastGate(first)?.approvedBy).toEqual([]);
    await source.decide(id, 'released');
    const held = await toSignOff(source.followRun(id, first.length));
    expect(lastGate(held)?.approvedBy).toEqual([{ id: 'u-asha', name: 'Asha Rao' }]);
    expect((await source.listApprovals()).approvals[0].state).toBe('second-person');
    await expect(source.decide(id, 'released')).rejects.toThrow(
      'You approved this once; a second person must approve it.',
    );
    await source.signIn('ravi@example.test', 'demo-only-1');
    await source.decide(id, 'released');
    const rest = await collect(source.followRun(id, first.length + held.length));
    expect(rest.map((event) => event.type)).toEqual(['decision', 'receipt', 'done']);
  });

  it('routes a question about the batch size to the higher role its pack names, which an Admin holds', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is the batch size within the limit?');
    const first = await toSignOff(source.followRun(id, 0));
    expect(lastGate(first)).toMatchObject({
      role: 'admin',
      authority: { rule: 'R7', clause: '7.2', role: 'Approver' },
    });
    expect((await source.listApprovals()).approvals[0]).toMatchObject({
      gateRole: 'admin',
      state: 'higher-role',
      higherRole: 'Approver',
      forMe: true,
    });
    await source.decide(id, 'released');
    expect((await collect(source.followRun(id, first.length)))[0]).toMatchObject({
      type: 'decision',
      outcome: 'released',
      by: 'Asha Rao',
    });
  });

  it('refuses the release to someone without that role, who may still withhold', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is the batch size within the limit?');
    await toSignOff(source.followRun(id, 0));
    await source.signUp('Ravi Kumar', 'ravi@example.test', 'demo-only-1');
    expect((await source.listApprovals()).approvals[0]).toMatchObject({ runId: id, forMe: false });
    await expect(source.decide(id, 'released')).rejects.toThrow(
      'This needs a higher role: Approver.',
    );
    await expect(source.decide(id, 'withheld', 'Not mine to decide.')).resolves.toBeUndefined();
  });
});

describe('fake ledger', () => {
  it("keeps a hash chain ending at the stored run's decision, intact and sealed to its checkpoint", async () => {
    const source = createFakeSource({ pace: 0 });
    const { entries, chain, checkpoint } = await source.listLedger();
    expect(entries.at(-1)).toMatchObject({
      seq: 1042,
      type: 'approval.decision',
      actor: 'Asha Rao',
      run: 'run-0142',
      refs: { outcome: 'released' },
    });
    entries.slice(1).forEach((one, index) => expect(one.prev).toBe(entries[index].hash));
    // Each hash is SHA-256 of the entry's other fields, as JSON with sorted keys (ledger.md).
    const sorted = (value: unknown): unknown =>
      value !== null && typeof value === 'object'
        ? Object.fromEntries(
            Object.entries(value)
              .sort(([a], [b]) => (a < b ? -1 : 1))
              .map(([key, inner]) => [key, sorted(inner)]),
          )
        : value;
    for (const { hash, sealed, group, ...fields } of entries) {
      void [sealed, group];
      expect(hash).toBe(
        createHash('sha256')
          .update(JSON.stringify(sorted(fields)))
          .digest('hex'),
      );
    }
    expect(chain).toEqual({ state: 'intact', to: 1042 });
    expect(checkpoint?.seq).toBe(1038);
    expect(entries.filter((one) => one.sealed).every((one) => one.seq <= 1038)).toBe(true);
    expect(entries.find((one) => one.seq === 1040)?.sealed).toBe(false);
  });

  it('gives each entry its group (Appendix B)', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setPackActive('batch-checks', true);
    const { entries } = await source.listLedger();
    expect(Object.fromEntries(entries.map((one) => [one.seq, one.group]))).toMatchObject({
      1035: 'administration',
      1036: 'evidence',
      1039: 'administration',
      1042: 'sign-off',
      1043: 'packs',
    });
  });

  it('grows by an entry when this source writes one', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setPackActive('batch-checks', true);
    const { entries, chain } = await source.listLedger();
    expect(entries.at(-1)).toMatchObject({
      seq: 1043,
      type: 'pack.activate',
      actor: 'Asha Rao',
      refs: { pack: 'batch-checks', version: '0.3.0' },
    });
    expect(entries.at(-1)?.prev).toBe(entries.at(-2)?.hash);
    expect(chain).toEqual({ state: 'intact', to: 1043 });
  });
});

describe('fake evidence pack', () => {
  it("lists what the stored run's pack holds, allows it, and writes an export entry", async () => {
    const source = createFakeSource({ pace: 0 });
    const pack = await source.getEvidencePack('run-0142');
    expect(pack).toMatchObject({
      runId: 'run-0142',
      name: 'run-0142 evidence pack.zip',
      classification: 'Internal',
      policy: { allowed: true },
    });
    const holds = Object.fromEntries((pack?.holds ?? []).map((one) => [one.part, one]));
    expect(Object.keys(holds)).toEqual([
      'Deliverables',
      'Ledger slice',
      'Rule pack',
      'Models',
      'Verification report',
      'Verifier',
    ]);
    expect(holds['Deliverables'].detail).toBe('CASE-0142 answer.docx');
    expect(holds['Ledger slice'].detail).toBe('Entries 1041 to 1042');
    expect(holds['Rule pack']).toMatchObject({ detail: 'Core@1.0.0' });
    expect(holds['Rule pack'].hash).toMatch(/^[0-9a-f]{64}$/);
    const { file, ledger } = await source.exportEvidencePack('run-0142');
    expect(file).toMatchObject({
      name: 'run-0142 evidence pack.zip',
      kind: 'zip',
      classification: 'Internal',
      state: 'ready',
    });
    expect(file.hash).toMatch(/^[0-9a-f]{64}$/);
    expect(ledger).toBe(1043);
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      seq: 1043,
      type: 'export',
      group: 'evidence',
      run: 'run-0142',
      outputs: file.hash,
    });
  });

  it('denies exporting a withheld run, naming the policy', async () => {
    const source = createFakeSource({ pace: 0 });
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    await toSignOff(source.followRun(id, 0));
    await source.decide(id, 'withheld');
    await collect(source.followRun(id, 0));
    const reason = 'This run was withheld, so nothing from it leaves 4CE.';
    expect((await source.getEvidencePack(id))?.policy).toEqual({
      allowed: false,
      policy: 'Released work only',
      reason,
    });
    await expect(source.exportEvidencePack(id)).rejects.toThrow(reason);
    expect(await source.getEvidencePack('nope')).toBeUndefined();
  });

  it('names the pack a run was asked under in its receipt and its evidence pack', async () => {
    const source = createFakeSource({ pace: 0 });
    await source.setPackActive('batch-checks', true);
    await source.setWorkingPack('batch-checks');
    const id = await source.ask('c-0143', 'Is the ratio within the limit?');
    await toSignOff(source.followRun(id, 0));
    await source.setWorkingPack('core');
    await source.decide(id, 'withheld', 'Not yet.');
    const events = await collect(source.followRun(id, 0));
    const hash = (await source.getPack('batch-checks'))?.hash;
    expect(events.findLast((event) => event.type === 'receipt')?.receipt.pack).toEqual({
      name: 'Batch checks',
      version: '0.3.0',
      hash,
    });
    const holds = (await source.getEvidencePack(id))?.holds ?? [];
    expect(holds.find((one) => one.part === 'Rule pack')).toEqual({
      part: 'Rule pack',
      detail: 'Batch checks@0.3.0',
      hash,
    });
  });
});

describe('fake verification', () => {
  const fingerprint = '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7';

  it("finds the stored run's release at entry 1042, with its details", async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.verifyRelease(fingerprint, 1042)).toMatchObject({
      fingerprint,
      result: 'released',
      entry: 1042,
      chain: { state: 'intact', to: 1042 },
      checkpoint: { seq: 1038 },
      release: { runId: 'run-0142', subject: 'CASE-0142', approver: 'Asha Rao' },
    });
    expect((await source.verifyRelease(fingerprint)).result).toBe('released');
  });

  it('has no record of another fingerprint, or of this one at another position', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.verifyRelease('a'.repeat(64))).toEqual({
      fingerprint: 'a'.repeat(64),
      result: 'unknown',
    });
    expect((await source.verifyRelease(fingerprint, 1041)).result).toBe('unknown');
  });

  it('leaves the release out for someone signed out, but still says when it was released', async () => {
    const source = createFakeSource({ pace: 0 });
    const { releasedAt } = await source.verifyRelease(fingerprint, 1042);
    expect(releasedAt).toEqual(expect.any(String));
    await source.signOut();
    const found = await source.verifyRelease(fingerprint, 1042);
    expect(found.result).toBe('released');
    expect(found.release).toBeUndefined();
    expect(found.releasedAt).toBe(releasedAt);
  });
});

describe('fake pack studio', () => {
  it('lists no packs to author without the Pack Author role, and refuses a draft', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listStudio()).toEqual({
      packs: [],
      author: false,
      approver: false,
      waiting: [],
    });
    await expect(source.startDraft('core')).rejects.toThrow(
      'Pack Studio needs the Pack Author role.',
    );
  });

  it("starts a draft from a pack's signed version, equal to it, with every test passing", async () => {
    const source = createFakeSource({ pace: 0 });
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'pack-author']);
    const home = await source.listStudio();
    expect(home.author).toBe(true);
    expect(home.packs.find((one) => one.id === 'core')).toEqual({
      id: 'core',
      title: 'Core',
      version: '1.0.0',
    });
    const draft = await source.startDraft('core');
    expect(draft).toMatchObject({ packId: 'core', title: 'Core', base: { version: '1.0.0' } });
    expect(draft.changes).toEqual([]);
    expect(draft.rules.map((one) => one.id)).toEqual(['R2', 'R3', 'R4', 'R5', 'R6']);
    expect(draft.rules[0].bands).toEqual([
      { upTo: 85, verdict: 'PASS', clause: '2.1', disposition: 'ACCEPT' },
      { verdict: 'FAIL', clause: '2.1' },
    ]);
    expect(draft.tests).toHaveLength(6);
    expect(draft.tests.every((one) => one.got === one.expect)).toBe(true);
    expect((await source.listStudio()).packs[0].draft).toEqual({
      base: '1.0.0',
      changes: 0,
      failing: 0,
    });
    expect(await source.getDraft('core')).toEqual(draft);
    expect(await source.getDraft('batch-checks')).toBeUndefined();
  });
});

describe('fake rule editing', () => {
  const drafting = async () => {
    const source = createFakeSource({ pace: 0 });
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'pack-author']);
    await source.startDraft('core');
    return source;
  };

  it("changes a band's limit, reruns the tests and records the change", async () => {
    const source = await drafting();
    const raised = await source.setBandLimit('core', 'R2', 0, 90);
    expect(raised.rules[0].bands?.[0].upTo).toBe(90);
    expect(raised.tests.every((one) => one.got === one.expect)).toBe(true);
    expect(raised.changes).toEqual([
      { rule: 'R2', what: "Band 1's limit", before: '85 %', after: '90 %' },
    ]);
    const lowered = await source.setBandLimit('core', 'R2', 0, 75);
    expect(lowered.tests.filter((one) => one.got !== one.expect).map((one) => one.id)).toEqual([
      'T1',
      'T2',
    ]);
    expect((await source.listStudio()).packs[0].draft).toEqual({
      base: '1.0.0',
      changes: 1,
      failing: 2,
    });
  });

  it('refuses a limit out of order, not a number, or on a band without one', async () => {
    const source = await drafting();
    await expect(source.setBandLimit('core', 'R3', 0, 46)).rejects.toThrow(
      "A limit must be below the next band's, 45 s.",
    );
    await expect(source.setBandLimit('core', 'R3', 1, 39)).rejects.toThrow(
      "A limit must be above the band before's, 40 s.",
    );
    await expect(source.setBandLimit('core', 'R2', 0, Number.NaN)).rejects.toBeInstanceOf(
      FieldError,
    );
    await expect(source.setBandLimit('core', 'R2', 1, 99)).rejects.toThrow(
      'The last band has no limit: it covers the rest.',
    );
    await expect(source.setBandLimit('core', 'R5', 0, 1)).rejects.toThrow(
      "Only a band rule's limits change here.",
    );
    await expect(source.setBandLimit('batch-checks', 'R2', 0, 1)).rejects.toThrow(
      'There is no draft of that pack.',
    );
  });
});

describe('fake signing', () => {
  const drafting = async () => {
    const source = createFakeSource({ pace: 0 });
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'pack-author']);
    await source.startDraft('core');
    return source;
  };

  it('signs a changed draft whose tests pass as a new version, with a pack.sign entry', async () => {
    const source = await drafting();
    await source.setBandLimit('core', 'R2', 0, 90);
    const signed = await source.signDraft('core', '1.1.0');
    expect(signed).toMatchObject({ version: '1.1.0', ledger: 1044 });
    expect(signed.hash).toMatch(/^[0-9a-f]{64}$/);
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      seq: 1044,
      type: 'pack.sign',
      group: 'packs',
      refs: { pack: 'core', version: '1.1.0', role: 'author' },
      outputs: signed.hash,
    });
    expect((await source.getPack('core'))?.versions[0]).toEqual({
      version: '1.1.0',
      hash: signed.hash,
      signers: ['Asha Rao'],
      ledger: 1044,
    });
    expect(await source.getDraft('core')).toBeUndefined();
  });

  it('refuses an unchanged draft, a failing test, and a version not after the base', async () => {
    const source = await drafting();
    await expect(source.signDraft('core', '1.1.0')).rejects.toThrow(
      'Nothing changed, so there is nothing to sign.',
    );
    await source.setBandLimit('core', 'R2', 0, 75);
    await expect(source.signDraft('core', '1.1.0')).rejects.toThrow(
      "T1 and T2 fail, so the draft can't be signed.",
    );
    await source.setBandLimit('core', 'R2', 0, 90);
    await expect(source.signDraft('core', '1.0.0')).rejects.toThrow(
      'The new version must come after 1.0.0.',
    );
    await expect(source.signDraft('core', 'next')).rejects.toBeInstanceOf(FieldError);
  });
});

describe('fake approving a version', () => {
  it("waits for an approver, refuses its author and anyone without the role, then takes a second person's", async () => {
    const source = createFakeSource({ pace: 0 });
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'pack-author', 'pack-approver']);
    await source.startDraft('core');
    await source.setBandLimit('core', 'R2', 0, 90);
    await source.signDraft('core', '1.1.0');
    expect((await source.listStudio()).waiting).toEqual([
      { packId: 'core', title: 'Core', version: '1.1.0', author: 'Asha Rao', ledger: 1044 },
    ]);
    await expect(source.approveVersion('core', '1.1.0')).rejects.toThrow(
      "Its author can't also approve it.",
    );
    const other = await source.signIn('ravi@example.test', 'demo-only-1');
    await expect(source.approveVersion('core', '1.1.0')).rejects.toThrow(
      'Approving a version needs the Pack Approver role.',
    );
    await source.setAccessRoles(other.id, ['pack-approver']);
    expect(await source.approveVersion('core', '1.1.0')).toEqual({ ledger: 1046 });
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      type: 'pack.sign',
      refs: { pack: 'core', version: '1.1.0', role: 'approver' },
    });
    expect((await source.getPack('core'))?.versions[0].signers).toEqual(['Asha Rao', 'ravi']);
    expect((await source.listStudio()).waiting).toEqual([]);
    await expect(source.approveVersion('core', '1.1.0')).rejects.toThrow(
      "That version isn't waiting for an approver.",
    );
  });
});

describe('fake installed skills', () => {
  // Asha starts as an Admin only; a Skill Approver is made in People.
  const approver = async (source: DataSource) => {
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'skill-approver']);
  };

  it('lists the stand-in skills, built-in first, with what each may do', async () => {
    const source = createFakeSource({ pace: 0 });
    const skills = await source.listInstalledSkills();
    expect(
      skills.map(({ id, source, version, status, scope, approversNeeded }) => ({
        id,
        source,
        version,
        status,
        scope,
        approversNeeded,
      })),
    ).toEqual([
      {
        id: 'cite-sources',
        source: 'built-in',
        version: '1.0.0',
        status: 'approved',
        scope: 'organisation',
        approversNeeded: 1,
      },
      {
        id: 'summarise-document',
        source: 'built-in',
        version: '1.0.0',
        status: 'approved',
        scope: 'organisation',
        approversNeeded: 1,
      },
      {
        id: 'reference-lookup',
        source: 'third-party',
        version: '0.3.0',
        status: 'draft',
        scope: undefined,
        approversNeeded: 2,
      },
      {
        id: 'weekly-summary',
        source: 'organisation',
        version: '1.1.0',
        status: 'disabled',
        scope: 'organisation',
        approversNeeded: 1,
      },
    ]);
    expect(skills.map((one) => one.permissions.documents)).toEqual([true, true, false, false]);
    expect(skills[2].permissions).toEqual({
      documents: false,
      tools: [],
      packs: [],
      scripts: ['scripts/lookup.py'],
      network: ['data.example.org'],
    });
    expect(skills[3].permissions.packs).toEqual([{ id: 'core', title: 'Core', tier: 1 }]);
    expect(skills[0].hash).toMatch(/^[0-9a-f]{64}$/);
  });

  it('opens one skill with its instructions, files, findings, tests, versions and ledger', async () => {
    const source = createFakeSource({ pace: 0 });
    const detail = await source.getInstalledSkill('reference-lookup');
    expect(detail?.instructions).toContain('# Look up reference data');
    expect(detail?.files.map((one) => one.path)).toEqual(['SKILL.md', 'scripts/lookup.py']);
    expect(detail?.files[1]).toMatchObject({ size: 86, text: expect.stringContaining('print(') });
    expect(detail?.findings).toEqual([
      { level: 'flag', file: 'scripts/lookup.py', text: 'Runs a script.' },
      { level: 'flag', file: 'SKILL.md', text: 'Reaches data.example.org over the network.' },
    ]);
    expect(detail?.tests).toEqual([{ name: 'Finds a value by its name', passed: true }]);
    expect(detail?.versions).toEqual([
      { version: '0.3.0', hash: detail?.skill.hash, installed: expect.any(Date) },
    ]);
    expect(detail?.ledger).toEqual([]);
    expect(detail?.mayApprove).toBe(false);
    await approver(source);
    expect((await source.getInstalledSkill('reference-lookup'))?.mayApprove).toBe(true);
    expect(await source.getInstalledSkill('missing')).toBeUndefined();
  });

  it('takes one approval from a Skill Approver, for the organisation, writing skill.approve', async () => {
    const source = createFakeSource({ pace: 0 });
    await expect(source.approveSkill('weekly-summary', 'organisation')).rejects.toThrow(
      'Approving a skill needs the Skill Approver role.',
    );
    await approver(source);
    const { skill, ledger } = await source.approveSkill('weekly-summary', 'organisation');
    expect(skill).toMatchObject({
      status: 'approved',
      scope: 'organisation',
      approvers: ['Asha Rao'],
    });
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      seq: ledger,
      type: 'skill.approve',
      group: 'skills',
      refs: { skill: 'weekly-summary', version: '1.1.0', for: 'organisation' },
    });
    expect((await source.getInstalledSkill('weekly-summary'))?.ledger).toEqual([
      { seq: ledger, type: 'skill.approve', at: expect.any(String), actor: 'Asha Rao' },
    ]);
    await expect(source.approveSkill('weekly-summary', 'organisation')).rejects.toThrow(
      'Only a draft or a disabled skill waits for approval.',
    );
  });

  it('waits for a second approver, someone else, for a skill that runs scripts or reaches the network', async () => {
    const source = createFakeSource({ pace: 0 });
    await approver(source);
    const first = await source.approveSkill('reference-lookup', 'organisation');
    expect(first.skill).toMatchObject({
      status: 'draft',
      scope: 'organisation',
      approvers: ['Asha Rao'],
    });
    await expect(source.approveSkill('reference-lookup', 'organisation')).rejects.toThrow(
      'A second approver must be someone else.',
    );
    const other = await source.signIn('ravi@example.test', 'demo-only-1');
    await source.setAccessRoles(other.id, ['skill-approver']);
    const group = await source.createGroup({
      name: 'Analysts',
      description: '',
      share: 'members',
      permissions: {},
    });
    await expect(source.approveSkill('reference-lookup', [group.id])).rejects.toThrow(
      'A second approval must cover what the first did.',
    );
    const second = await source.approveSkill('reference-lookup', 'organisation');
    expect(second.skill).toMatchObject({ status: 'approved', approvers: ['Asha Rao', 'ravi'] });
  });

  it('approves for chosen groups by name, and needs at least one', async () => {
    const source = createFakeSource({ pace: 0 });
    await approver(source);
    const group = await source.createGroup({
      name: 'Analysts',
      description: '',
      share: 'members',
      permissions: {},
    });
    await expect(source.approveSkill('weekly-summary', [])).rejects.toThrow(
      'Choose the organisation or at least one group.',
    );
    await expect(source.approveSkill('weekly-summary', ['no-such-group'])).rejects.toThrow(
      'No such group.',
    );
    const { skill, ledger } = await source.approveSkill('weekly-summary', [group.id]);
    expect(skill.scope).toEqual(['Analysts']);
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      seq: ledger,
      refs: { for: group.id },
    });
  });

  it('disables an approved skill at once, and uninstalls one that came from outside', async () => {
    const source = createFakeSource({ pace: 0 });
    const disabled = await source.disableSkill('cite-sources');
    expect(disabled.skill.status).toBe('disabled');
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      seq: disabled.ledger,
      type: 'skill.disable',
      group: 'skills',
      refs: { skill: 'cite-sources', version: '1.0.0' },
    });
    await expect(source.disableSkill('reference-lookup')).rejects.toThrow(
      'Only an approved skill can be disabled.',
    );
    await expect(source.uninstallSkill('summarise-document')).rejects.toThrow(
      "A built-in skill can't be uninstalled; disable it instead.",
    );
    const { ledger } = await source.uninstallSkill('reference-lookup');
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      seq: ledger,
      type: 'skill.uninstall',
      refs: { skill: 'reference-lookup', version: '0.3.0' },
    });
    expect((await source.listInstalledSkills()).map((one) => one.id)).not.toContain(
      'reference-lookup',
    );
    expect(await source.getInstalledSkill('reference-lookup')).toBeUndefined();
  });

  // A skill's folder, as the browser hands it over once it's chosen.
  const folder = (more: Record<string, string> = {}, asks = 'collections: read') =>
    Object.entries({
      'SKILL.md': `---\nname: compare-bids\ndescription: A table of bids.\nversion: 1.0.0\nlicense: MIT\n${asks}\n---\n\nCompare each bid.\n`,
      ...more,
    }).map(([path, text]) => {
      const file = new File([text], path);
      Object.defineProperty(file, 'webkitRelativePath', { value: `compare-bids/${path}` });
      return file;
    });
  // The steps an install finishes, and why the next one was refused, if it was.
  const install = async (source: DataSource, files: File[]) => {
    const steps: SkillInstallStep[] = [];
    try {
      for await (const step of source.installSkill(files)) steps.push(step);
    } catch (error) {
      return { steps, refused: error instanceof Error ? error.message : String(error) };
    }
    return { steps };
  };

  it('installs a skill as a draft, one step at a time, writing skill.install', async () => {
    const source = createFakeSource({ pace: 0 });
    const files = folder(
      { 'scripts/table.py': 'print(1)\n', 'tests/gaps.md': 'Every gap is flagged.\n' },
      'collections: read\ntools: sheets.read\npacks: core',
    );
    const { steps, refused } = await install(source, files);
    expect(refused).toBeUndefined();
    const findings = [{ level: 'flag', file: 'scripts/table.py', text: 'Runs a script.' }];
    expect(steps).toEqual([
      { step: 'validate', name: 'compare-bids', version: '1.0.0', files: 3 },
      { step: 'scan', findings },
      {
        step: 'permissions',
        permissions: {
          documents: true,
          tools: ['sheets.read'],
          packs: [{ id: 'core', title: 'Core', tier: 1 }],
          scripts: ['scripts/table.py'],
          network: [],
        },
      },
      { step: 'dependencies' },
      {
        step: 'draft',
        skill: expect.objectContaining({
          id: 'compare-bids',
          source: 'third-party',
          status: 'draft',
          approversNeeded: 2,
          approvers: [],
          installedBy: 'Asha Rao',
        }),
        ledger: expect.any(Number),
      },
    ]);
    const detail = await source.getInstalledSkill('compare-bids');
    expect(detail).toMatchObject({ findings, tests: [{ name: 'tests/gaps.md' }] });
    expect((await source.listLedger()).entries.at(-1)).toMatchObject({
      type: 'skill.install',
      group: 'skills',
      refs: { skill: 'compare-bids', version: '1.0.0' },
      outputs: detail?.skill.hash,
    });
    expect((await source.listInstalledSkills()).map((one) => one.id)).toEqual([
      'cite-sources',
      'summarise-document',
      'compare-bids',
      'reference-lookup',
      'weekly-summary',
    ]);
  });

  it.each([
    ['no SKILL.md', [], [new File(['a'], 'a.md')], 'There is no SKILL.md at the top of the skill.'],
    [
      'a password in its files',
      ['validate'],
      folder({ 'scripts/a.py': `password = "${'x'.repeat(12)}"` }),
      'scripts/a.py holds what looks like a key or a password.',
    ],
    [
      'a pack that is not installed',
      ['validate', 'scan'],
      folder({}, 'packs: missing'),
      "compare-bids needs the pack missing, which isn't installed.",
    ],
    [
      'packages it does not bring',
      ['validate', 'scan', 'permissions'],
      folder({ 'requirements.txt': 'tables==1.0\n' }),
      "requirements.txt names packages the skill doesn't bring with it.",
    ],
  ])('refuses a skill with %s at the step that finds it, and keeps nothing', async (...given) => {
    const [, done, files, reason] = given;
    const source = createFakeSource({ pace: 0 });
    const before = (await source.listLedger()).entries.length;
    const { steps, refused } = await install(source, files);
    expect(steps.map((one) => one.step)).toEqual(done);
    expect(refused).toBe(reason);
    expect(await source.listInstalledSkills()).toHaveLength(4);
    expect((await source.listLedger()).entries).toHaveLength(before);
  });

  it('installs a skill once, and for an Admin or a Skill Approver only', async () => {
    const source = createFakeSource({ pace: 0 });
    await install(source, folder());
    expect(await install(source, folder())).toEqual({
      steps: [],
      refused: 'compare-bids is already installed.',
    });
    await source.uninstallSkill('compare-bids');
    const other = await source.signUp('Ravi', 'ravi@example.test', 'demo-only-1');
    expect(await install(source, folder())).toEqual({
      steps: [],
      refused: 'Installing a skill needs the Admin or Skill Approver role.',
    });
    await source.setAccessRoles(other.id, ['skill-approver']);
    expect((await install(source, folder())).steps).toHaveLength(5);
  });

  it('lists anyone who manages none the approved skills that reach them', async () => {
    const source = createFakeSource({ pace: 0 });
    await approver(source);
    const group = await source.createGroup({
      name: 'Analysts',
      description: '',
      share: 'members',
      permissions: {},
    });
    await source.approveSkill('weekly-summary', [group.id]);
    const listed = async () => (await source.listInstalledSkills()).map((one) => one.id);
    expect(await listed()).toHaveLength(4);
    const ravi = await source.signUp('Ravi', 'ravi@example.test', 'demo-only-1');
    // Not the draft, nor the one approved for a group Ravi isn't in.
    expect(await listed()).toEqual(['cite-sources', 'summarise-document']);
    await source.setGroupMember(group.id, ravi.id, true);
    expect(await listed()).toEqual(['cite-sources', 'summarise-document', 'weekly-summary']);
  });

  it('keeps nothing of an install left before its last step', async () => {
    const source = createFakeSource({ pace: 0 });
    const leaving = new AbortController();
    for await (const { step } of source.installSkill(folder(), leaving.signal))
      if (step === 'dependencies') leaving.abort();
    expect(await source.getInstalledSkill('compare-bids')).toBeUndefined();
  });
});

describe('fake access roles', () => {
  it("gives the signed-in person's own access roles, and none once they sign out", async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.myAccessRoles()).toEqual(['admin']);
    const [self] = await source.listAccess();
    await source.setAccessRoles(self.id, ['admin', 'skill-approver']);
    expect(await source.myAccessRoles()).toEqual(['admin', 'skill-approver']);
    await source.signOut();
    expect(await source.myAccessRoles()).toEqual([]);
  });

  it('goes by the roles it is given instead, when a server knows the person', async () => {
    let roles: AccessRole[] = [];
    const source = createFakeSource({ pace: 0, roles: async () => roles });
    // Its own person is an Admin; the person it is told of holds nothing yet.
    expect(await source.myAccessRoles()).toEqual([]);
    expect(await source.listStudio()).toMatchObject({ author: false, approver: false });
    expect((await source.listApprovals()).roles).toEqual([]);
    expect((await source.listCollections()).mayCreate).toBe(false);
    const refused = 'Installing a skill needs the Admin or Skill Approver role.';
    await expect(source.installSkill([])[Symbol.asyncIterator]().next()).rejects.toThrow(refused);
    await expect(source.startDraft('core')).rejects.toThrow('needs the Pack Author role');
    await expect(source.approveVersion('core', '9.9.9')).rejects.toThrow('Pack Approver role');
    await expect(source.approveSkill('reference-lookup', 'organisation')).rejects.toThrow(
      'Approving a skill needs the Skill Approver role.',
    );

    // Given roles on the server, they count from the next call.
    roles = ['reviewer', 'pack-author', 'pack-approver', 'skill-approver'];
    expect(await source.listStudio()).toMatchObject({ author: true, approver: true });
    expect((await source.listApprovals()).roles).toEqual(roles);
    expect((await source.listCollections()).mayCreate).toBe(true);
    expect((await source.getInstalledSkill('reference-lookup'))?.mayApprove).toBe(true);
    expect(await source.startDraft('core')).toMatchObject({ packId: 'core' });
    await expect(source.approveVersion('core', '9.9.9')).rejects.toThrow("isn't waiting");
  });

  it("lists each person's access, their roles starting from their account's role", async () => {
    const source = createFakeSource({ pace: 0 });
    const [self, other] = await source.listAccess();
    expect(self).toMatchObject({ roles: ['admin'], groups: [], locked: false });
    expect(other).toMatchObject({ name: '4CE Administrator', roles: ['admin'], locked: false });
    const group = await source.createGroup({
      name: 'Reviewers',
      description: '',
      share: 'members',
      permissions: {},
    });
    await source.setGroupMember(group.id, other.id, true);
    const added = await source.addUser({
      name: 'Ravi Kumar',
      email: 'ravi@example.test',
      password: 'demo-only-2',
      role: 'user',
    });
    const people = await source.listAccess();
    expect(people.find((one) => one.id === other.id)?.groups).toEqual(['Reviewers']);
    expect(people.find((one) => one.id === added.id)?.roles).toEqual(['author']);
  });

  it("gives the packs' names for the roles; Core keeps the core names", async () => {
    const source = createFakeSource({ pace: 0 });
    const names = Object.fromEntries(
      (await source.listPacks()).map((one) => [one.id, one.vocabulary.roles]),
    );
    expect(names).toEqual({
      core: undefined,
      'batch-checks': { reviewer: 'Release reviewer' },
      'document-checks': { reviewer: 'Document checker' },
      'dimension-checks': { reviewer: 'Part checker' },
    });
  });

  it('sets roles and locks with a config.change entry, and keeps the last unlocked Admin', async () => {
    const source = createFakeSource({ pace: 0 });
    const [self, other] = await source.listAccess();
    const given = await source.setAccessRoles(other.id, ['admin', 'reviewer']);
    expect(given).toMatchObject({ person: { roles: ['admin', 'reviewer'] }, ledger: 1043 });
    expect(await source.setLocked(other.id, true)).toMatchObject({
      person: { locked: true },
      ledger: 1044,
    });
    await expect(source.setAccessRoles(self.id, ['author'])).rejects.toThrow(
      /is the last unlocked Admin/,
    );
    await expect(source.setLocked(self.id, true)).rejects.toThrow(/is the last unlocked Admin/);
    await source.setLocked(other.id, false);
    const taken = await source.setAccessRoles(self.id, ['author']);
    expect(taken.person.roles).toEqual(['author']);
    expect((await source.listAccess())[0].roles).toEqual(['author']);
    await expect(source.setLocked('nobody', true)).rejects.toThrow(/No such person/);
  });
});

describe('fake notices', () => {
  const imported: Notice = {
    name: 'marked',
    version: '18.1.1',
    licence: 'MIT',
    use: 'imported',
    source: 'https://github.com/markedjs/marked',
    text: 'MIT License',
  };
  const service: Notice = {
    name: 'Object store',
    version: '1.0',
    use: 'service',
    image: 'store:1.0@sha256:0a1b',
    source: 'https://example.org/store/tree/v1.0',
    text: 'Store notice\n\nStore licence',
  };
  const answer = (body: unknown, status = 200) =>
    vi
      .fn<typeof globalThis.fetch>()
      .mockResolvedValue(new Response(JSON.stringify(body), { status }));

  it("reads the build's notices list from the app's origin", async () => {
    const fetch = answer([imported, service]);
    expect(await createFakeSource({ pace: 0 }).listNotices(fetch)).toEqual([imported, service]);
    expect(fetch).toHaveBeenCalledWith('/third-party-notices.json');
  });

  it("refuses a list that isn't shaped as notices, and says when none loads", async () => {
    const source = createFakeSource({ pace: 0 });
    const malformed = [
      { notices: [imported] },
      [],
      [{ ...imported, use: 'bundled' }],
      [{ ...service, version: 1 }],
      [{ ...service, source: 'javascript:alert(1)' }],
    ];
    for (const body of malformed)
      await expect(source.listNotices(answer(body))).rejects.toThrow(/malformed/);
    await expect(source.listNotices(answer('', 404))).rejects.toThrow(/Couldn't load/);
    const offline = vi
      .fn<typeof globalThis.fetch>()
      .mockRejectedValue(new TypeError('Failed to fetch'));
    await expect(source.listNotices(offline)).rejects.toThrow(/Couldn't load/);
  });
});

describe('fake notes', () => {
  it('creates, edits, deletes and restores notes, and streams an enhanced version', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listNotes()).toEqual([]);
    const note = await source.createNote({
      title: 'Weekly review',
      content: 'item 3 needs review',
    });
    await source.updateNote(note.id, {
      title: 'Weekly review',
      content: 'Item 3 needs a second look.',
    });
    expect((await source.getNote(note.id))?.content).toBe('Item 3 needs a second look.');
    let text = '';
    for await (const piece of source.enhanceNote('item 3 needs review')) text += piece;
    expect(text.length).toBeGreaterThan(0);
    await source.deleteNote(note.id);
    expect(await source.listNotes()).toEqual([]);
    await source.restoreNote(note.id);
    expect(await source.listNotes()).toHaveLength(1);
  });
});

describe('fake channels', () => {
  it('lists channels with messages, sends, reacts, pins, edits, deletes and restores', async () => {
    const source = createFakeSource({ pace: 0 });
    const [general] = await source.listChannels();
    expect(general.name).toBe('general');
    const before = await source.listChannelMessages(general.id);
    expect(before.length).toBeGreaterThan(0);
    const sent = await source.sendChannelMessage(general.id, {
      content: 'Hello team',
      replyTo: before[0].id,
    });
    await source.reactChannelMessage(sent.id, '👍');
    await source.pinChannelMessage(sent.id, true);
    await source.editChannelMessage(sent.id, 'Hello everyone');
    const after = (await source.listChannelMessages(general.id)).at(-1);
    expect(after).toMatchObject({
      content: 'Hello everyone',
      pinned: true,
      replyTo: before[0].id,
      edited: true,
    });
    expect(after?.reactions['👍']).toHaveLength(1);
    await source.deleteChannelMessage(sent.id);
    expect(await source.listChannelMessages(general.id)).toHaveLength(before.length);
    const made = await source.createChannel({ name: 'line-3', description: '' });
    expect((await source.listChannels()).map((one) => one.name)).toContain('line-3');
    await source.deleteChannel(made.id);
    expect((await source.adminLedger())[0].action).toBe('channel.delete');
    expect((await source.channelTyping(general.id)).length).toBeGreaterThanOrEqual(0);
  });
});

describe('fake playground', () => {
  it('streams a chat reply and a completion', async () => {
    const source = createFakeSource({ pace: 0 });
    let reply = '';
    for await (const piece of source.playgroundStream({
      kind: 'chat',
      system: '',
      messages: [{ role: 'user', content: 'Hi' }],
      model: '4ce-tony',
    }))
      reply += piece;
    expect(reply.length).toBeGreaterThan(0);
    let more = '';
    for await (const piece of source.playgroundStream({
      kind: 'completion',
      prompt: 'Once upon',
      model: '4ce-tony',
    }))
      more += piece;
    expect(more.length).toBeGreaterThan(0);
  });
});

describe('fake calendar', () => {
  it('keeps calendars and events, and deletes and restores events', async () => {
    const source = createFakeSource({ pace: 0 });
    const [mine] = await source.listCalendars();
    expect(mine.name).toBe('Personal');
    const extra = await source.createCalendar({ name: 'Team', color: 'green' });
    const start = new Date(2026, 10, 12, 9);
    const event = await source.saveEvent({
      calendarId: extra.id,
      title: 'Review',
      start,
      end: new Date(2026, 10, 12, 10),
      allDay: false,
      repeat: 'none',
      reminder: 'none',
      location: '',
      description: '',
    });
    expect((await source.listEvents()).map((one) => one.title)).toContain('Review');
    await source.saveEvent({ ...event, title: 'Weekly review' });
    expect((await source.listEvents()).find((one) => one.id === event.id)?.title).toBe(
      'Weekly review',
    );
    await source.deleteEvent(event.id);
    expect(await source.listEvents()).toEqual([]);
    await source.restoreEvent(event.id);
    expect(await source.listEvents()).toHaveLength(1);
  });
});

describe('fake automations', () => {
  it('saves, runs, deletes and restores automations', async () => {
    const source = createFakeSource({ pace: 0 });
    expect(await source.listAutomations()).toEqual([]);
    const made = await source.saveAutomation({
      name: 'Morning summary',
      prompt: 'Summarise yesterday',
      model: '4ce-tony',
      schedule: { kind: 'daily', time: '09:00' },
      destination: 'chat',
      active: true,
    });
    await source.runAutomation(made.id);
    expect((await source.listAutomations())[0].runs).toHaveLength(1);
    await source.deleteAutomation(made.id);
    expect(await source.listAutomations()).toEqual([]);
    await source.restoreAutomation(made.id);
    expect(await source.listAutomations()).toHaveLength(1);
  });
});

describe('fake admin leftovers', () => {
  it("keeps a person's avatar choice and lists their chats", async () => {
    const source = createFakeSource({ pace: 0 });
    const [self, other] = await source.listUsers();
    await source.updateUser(other.id, {
      name: other.name,
      email: other.email,
      role: other.role,
      avatar: 'initials',
    });
    expect((await source.listUsers())[1].avatar).toBe('initials');
    expect((await source.userChats(self.id)).length).toBeGreaterThan(0);
    expect(await source.userChats(other.id)).toEqual([]);
  });
});

describe('fake collections', () => {
  const sha = (text: string) => createHash('sha256').update(text).digest('hex');
  const pdf = (name: string, text = '%PDF-1.7 stand-in') =>
    new File([text], name, { type: 'application/pdf' });
  // Watches a collection until each named document has finished ingest, giving their last states.
  const settled = async (source: DataSource, collection: string, ids: string[]) => {
    for await (const view of source.watchCollection(collection)) {
      const mine = view?.documents.filter((one) => ids.includes(one.id)) ?? [];
      if (mine.every((one) => one.state === 'indexed' || one.state === 'failed')) return mine;
    }
    return [];
  };
  const plantNotes = async (source: DataSource) =>
    (await source.listCollections()).collections.find((one) => one.id === 'plant-notes');

  it('lists the stand-in collections with their counts, last ingest and owner', async () => {
    const { collections, mayCreate } = await createFakeSource({ pace: 0 }).listCollections();
    expect(mayCreate).toBe(true);
    expect(collections.map((one) => one.name)).toEqual(['Batch reports', 'Plant notes']);
    expect(collections[0]).toMatchObject({
      documents: 2,
      ingesting: 0,
      owner: { name: '4CE Administrator' },
    });
    expect(collections[0].lastIngest).toBeInstanceOf(Date);
  });

  it('creates a collection the person owns, listed by name, and refuses a blank name', async () => {
    const source = createFakeSource({ pace: 0 });
    const made = await source.createCollection({ name: ' Supplier audits ', description: '' });
    expect(made).toMatchObject({
      name: 'Supplier audits',
      documents: 0,
      owner: { name: 'Asha Rao' },
    });
    await source.createCollection({ name: 'audit notes', description: '' });
    const { collections } = await source.listCollections();
    // By name, whatever its case, as the server lists them.
    expect(collections.map((one) => one.name)).toEqual([
      'audit notes',
      'Batch reports',
      'Plant notes',
      'Supplier audits',
    ]);
    await expect(source.createCollection({ name: ' ', description: '' })).rejects.toThrow(
      FieldError,
    );
  });

  it('lets every approved account create a collection, and only its owner or an Admin upload', async () => {
    const source = createFakeSource({ pace: 0 });
    const ravi = await source.signUp('Ravi Iyer', 'ravi@example.org', 'unused');
    for (const role of ['author', 'viewer'] as const) {
      await source.setAccessRoles(ravi.id, [role]);
      expect((await source.listCollections()).mayCreate).toBe(true);
      const made = await source.createCollection({ name: `By a ${role}`, description: '' });
      expect(made.owner.id).toBe(ravi.id);
    }
    const view = source.watchCollection('plant-notes')[Symbol.asyncIterator]();
    expect((await view.next()).value).toMatchObject({ mayUpload: false });
    await expect(source.uploadDocument('plant-notes', pdf('a.pdf'))).rejects.toThrow(
      /owner or an Admin/,
    );
    // No role at all is an account nobody has approved.
    await source.setAccessRoles(ravi.id, []);
    expect((await source.listCollections()).mayCreate).toBe(false);
    await expect(source.createCollection({ name: 'Mine', description: '' })).rejects.toThrow(
      /approved/,
    );
  });

  it('moves an upload through ingest one state at a time, then counts it and writes file.write', async () => {
    vi.useFakeTimers();
    const source = createFakeSource({ pace: 1 });
    const watch = source.watchCollection('plant-notes')[Symbol.asyncIterator]();
    await watch.next();
    const { document, duplicate } = await source.uploadDocument(
      'plant-notes',
      pdf('Weekly checks.pdf', '%PDF-1.7 weekly checks'),
    );
    expect(duplicate).toBe(false);
    expect(document).toMatchObject({
      name: 'Weekly checks.pdf',
      kind: 'pdf',
      state: 'uploading',
      hash: sha('%PDF-1.7 weekly checks'),
      addedBy: 'Asha Rao',
    });
    const seen: string[] = [];
    while (seen.at(-1) !== 'indexed') {
      const next = watch.next();
      if (seen.length) await vi.advanceTimersToNextTimerAsync();
      const view: CollectionView | undefined = (await next).value;
      seen.push(view?.documents.find((one) => one.id === document.id)?.state ?? '');
    }
    expect(seen).toEqual(['uploading', 'scanning', 'parsing', 'indexed']);
    expect(await plantNotes(source)).toMatchObject({ documents: 3, ingesting: 0 });
    const last = (await source.listLedger()).entries.at(-1);
    expect(last).toMatchObject({
      type: 'file.write',
      group: 'evidence',
      outputs: sha('%PDF-1.7 weekly checks'),
      refs: { file: document.id, size: '22', content_type: 'application/pdf' },
    });
  });

  it('recognises the same content uploaded again by its hash, and adds nothing', async () => {
    const source = createFakeSource({ pace: 0 });
    const first = await source.uploadDocument('plant-notes', pdf('a.pdf', '%PDF-1.7 same'));
    await settled(source, 'plant-notes', [first.document.id]);
    const again = await source.uploadDocument('plant-notes', pdf('copy.pdf', '%PDF-1.7 same'));
    expect(again.duplicate).toBe(true);
    expect(again.document).toMatchObject({ id: first.document.id, name: 'a.pdf' });
    expect(await plantNotes(source)).toMatchObject({ documents: 3 });
  });

  it('refuses a type or a size outside the limits, saying which', async () => {
    const source = createFakeSource({ pace: 0 });
    await expect(
      source.uploadDocument('plant-notes', new File(['MZ'], 'tool.exe')),
    ).rejects.toThrow(/PDF, DOCX, XLSX, PPTX, TXT, MD and CSV/);
    const big = pdf('big.pdf');
    Object.defineProperty(big, 'size', { value: 50 * 1024 * 1024 + 1 });
    await expect(source.uploadDocument('plant-notes', big)).rejects.toThrow(/up to 50 MB/);
  });

  it("fails a file the scan flags, or one that can't be read, with the reason, counting neither", async () => {
    const source = createFakeSource({ pace: 0 });
    const uploads = [];
    for (const file of [
      new File(['A test file: EICAR-STANDARD-ANTIVIRUS-TEST-FILE'], 'notes.txt'),
      pdf('scan.pdf', 'not a pdf'),
      new File([''], 'empty.txt'),
    ])
      uploads.push(await source.uploadDocument('plant-notes', file));
    const done = await settled(
      source,
      'plant-notes',
      uploads.map((one) => one.document.id),
    );
    expect(done.map(({ name, state, reason }) => ({ name, state, reason }))).toEqual([
      { name: 'empty.txt', state: 'failed', reason: 'No text could be read from it.' },
      { name: 'scan.pdf', state: 'failed', reason: "It couldn't be read as a PDF." },
      { name: 'notes.txt', state: 'failed', reason: 'The malware scan flagged it.' },
    ]);
    expect(await plantNotes(source)).toMatchObject({ documents: 2, ingesting: 0 });
  });

  it('watches a collection that does not exist as nothing, once', async () => {
    const views = await collect(createFakeSource({ pace: 0 }).watchCollection('nope'));
    expect(views).toEqual([undefined]);
  });
});

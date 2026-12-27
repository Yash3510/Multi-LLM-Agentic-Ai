// A fake data source for building the screens before the 4CE API exists: a few stored chats and
// a scripted answer replayed with realistic pacing. Nothing leaves the browser. The content is
// sector-neutral (rules R2 to R7, ids like CASE-0142).
import type {
  Assessment,
  Pack,
  Case,
  CaseList,
  Receipt,
  Chat,
  ChatSummary,
  DataSource,
  Prompt,
  PromptVersion,
  Tool,
  UserSettings,
  Automation,
  Calendar,
  CalendarEvent,
  Channel,
  ChannelMessage,
  Note,
  Notice,
  ServerFunction,
  Feedback,
  LeaderboardEntry,
  Group,
  StoredPermissions,
  AdminUser,
  AccessRole,
  BandVerdict,
  Draft,
  StudioRule,
  EvidencePack,
  Approval,
  Gate,
  LedgerGroup,
  LedgerRecord,
  LedgerView,
  UserAccess,
  LedgerEntry,
  Profile,
  Usage,
  UsageDay,
  Memory,
  Collection,
  CollectionDocument,
  CollectionList,
  CollectionView,
  Evidence,
  FileInfo,
  IngestState,
  InstalledSkill,
  Message,
  Run,
  RunEvent,
  RunPack,
  SkillDetail,
  SkillScope,
  SkillSource,
  SkillStatus,
  StreamEvent,
  UploadLimits,
  User,
  WorkspaceItem,
  WorkspaceModel,
} from './types';
import { FieldError } from './errors';
import { ends, sleep } from './runs';
import {
  checkDependencies,
  kindOf,
  readSkill,
  scanSkill,
  validateSkill,
  type SkillFile,
  type SkillManifest,
} from './skill-install';
import { deriveRun } from './stages';

const hoursAgo = (hours: number) => new Date(Date.now() - hours * 3_600_000);

const ANSWER =
  'Yes. **R2 · Ratio** for CASE-0142 is 82.5 %, within the 85 % limit [1].\n\n' +
  '| Batch | Ratio | Limit |\n| --- | ---: | ---: |\n| Second | 82.5 % | 85 % |\n\n' +
  '- The reading comes from the second batch report [2].\n' +
  '- The first batch has no ratio recorded, so it was not assessed.';

/** An event before it is stamped with its arrival time. */
type Unstamped = {
  [K in StreamEvent['type']]: Omit<Extract<StreamEvent, { type: K }>, 'at'>;
}[StreamEvent['type']];

type Step = { after: number; event: Unstamped };

/** The run, step by step: each waits `after` ms (scaled by the pace) before its event. */
function script(): Step[] {
  const words = ANSWER.match(/\S+\s*/g) ?? [];
  return [
    {
      after: 400,
      event: {
        type: 'status',
        stage: 'planner',
        description: 'Planner: reading the request and choosing the crew',
      },
    },
    {
      after: 1200,
      event: {
        type: 'status',
        stage: 'reader',
        description: 'Reader: searching the knowledge base',
      },
    },
    {
      after: 300,
      event: {
        type: 'tool',
        call: { id: 't1', name: 'knowledge_search', input: 'R2 ratio CASE-0142', state: 'running' },
      },
    },
    {
      after: 900,
      event: {
        type: 'tool',
        call: {
          id: 't1',
          name: 'knowledge_search',
          input: 'R2 ratio CASE-0142',
          output: '2 passages',
          state: 'done',
        },
      },
    },
    {
      after: 100,
      event: {
        type: 'source',
        source: { index: 1, title: 'Rule R2 · Ratio', passage: 'The ratio shall not exceed 85 %.' },
      },
    },
    {
      after: 100,
      event: {
        type: 'source',
        source: {
          index: 2,
          title: 'CASE-0142 second batch report',
          passage: 'Measured ratio: 82.5 %.',
          evidenceId: 'ev-0142-2',
        },
      },
    },
    {
      after: 600,
      event: {
        type: 'status',
        stage: 'analyst',
        description: 'Analyst: comparing the reading with the limit',
      },
    },
    {
      after: 2600,
      event: { type: 'status', stage: 'author', description: 'Author: drafting the answer' },
    },
    ...words.map((text, index) => ({
      after: index === 0 ? 400 : 45,
      event: { type: 'delta' as const, text },
    })),
    {
      after: 500,
      event: {
        type: 'status',
        stage: 'challenger',
        description: 'Challenger: checking every figure against its source',
      },
    },
    {
      after: 2400,
      event: {
        type: 'status',
        stage: 'challenger',
        description: 'Challenger: pass, every figure is supported',
      },
    },
    {
      after: 300,
      event: { type: 'status', stage: 'sign-off', description: 'Waiting for sign-off' },
    },
    {
      after: 200,
      event: {
        type: 'sign-off',
        request: {
          checks: [
            { label: 'R2 · Ratio within its limit', verdict: 'pass', cites: [1, 2] },
            { label: 'Every figure has a source', verdict: 'pass', cites: [2] },
          ],
        },
      },
    },
  ];
}

function replanned(): Step[] {
  const run = script();
  const author = run.findIndex(
    (step) => step.event.type === 'status' && step.event.stage === 'author',
  );
  const challenger = run.findIndex(
    (step) => step.event.type === 'status' && step.event.stage === 'challenger',
  );
  const deltas = run.slice(author + 1, challenger);
  const signOff = run.at(-1);
  const request = signOff?.event.type === 'sign-off' ? signOff.event.request : { checks: [] };
  return [
    ...run.slice(0, author + 1),
    {
      after: 2200,
      event: {
        type: 'status',
        stage: 'challenger',
        description: 'Challenger: fail, the ratio is rounded without saying so',
      },
    },
    {
      after: 600,
      event: {
        type: 'status',
        stage: 'replan',
        description: 'Replanned, with the objections attached for the Analyst and Author',
      },
    },
    {
      after: 500,
      event: {
        type: 'status',
        stage: 'analyst',
        description: 'Analyst: checking the exact reading',
      },
    },
    {
      after: 1800,
      event: { type: 'status', stage: 'author', description: 'Author: revising the answer' },
    },
    ...deltas,
    {
      after: 500,
      event: {
        type: 'status',
        stage: 'challenger',
        description: 'Challenger: pass, every figure is supported',
      },
    },
    {
      after: 300,
      event: { type: 'status', stage: 'sign-off', description: 'Waiting for sign-off' },
    },
    {
      after: 200,
      event: {
        type: 'sign-off',
        request: {
          ...request,
          revision: {
            try: 2,
            objections: [{ by: 'Challenger', text: 'The ratio is rounded without saying so.' }],
            changes: [
              {
                removed: 'Yes. R2 · Ratio for CASE-0142 is about 83 %, within the limit [1].',
                added: 'Yes. R2 · Ratio for CASE-0142 is 82.5 %, within the 85 % limit [1].',
              },
            ],
          },
        },
      },
    },
  ];
}

function failing(): Step[] {
  return [
    ...script().slice(0, 7),
    { after: 800, event: { type: 'error', message: 'All connection attempts failed' } },
  ];
}

/** The second batch report as read: two pages drawn as images, with five observations. */
const PAGE = [
  '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800" font-family="sans-serif">',
  '<rect width="600" height="800" fill="white"/>',
  '<text x="60" y="90" font-size="26">CASE-0142 · Second batch report</text>',
  '<line x1="60" y1="115" x2="540" y2="115" stroke="black"/>',
  '<text x="60" y="200" font-size="28">Batch</text><text x="200" y="200" font-size="28">Second</text>',
  '<text x="60" y="260" font-size="28">Ratio</text><text x="200" y="260" font-size="28">82.5 %</text>',
  '<text x="60" y="320" font-size="28">Duration</text><text x="200" y="320" font-size="28">42 s</text>',
  '</svg>',
].join('');

/** Its second page, with longer labels, so the values sit further right. */
const PAGE_2 = [
  '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="800" font-family="sans-serif">',
  '<rect width="600" height="800" fill="white"/>',
  '<text x="60" y="90" font-size="26">CASE-0142 · Second batch report, page 2</text>',
  '<line x1="60" y1="115" x2="540" y2="115" stroke="black"/>',
  '<text x="60" y="200" font-size="28">Temperature</text><text x="270" y="200" font-size="28">21 °C</text>',
  '<text x="60" y="260" font-size="28">Checked on</text><text x="270" y="260" font-size="28">8 Oct 2026</text>',
  '</svg>',
].join('');

const box = (top: number, left = 190, width = 150) => ({
  x: left / 600,
  y: top / 800,
  width: width / 600,
  height: 44 / 800,
});

const EVIDENCE: Evidence[] = [
  {
    id: 'ev-0142-2',
    name: 'CASE-0142 second batch report',
    kind: 'Batch report',
    pages: [PAGE, PAGE_2].map((svg) => ({
      image: `data:image/svg+xml,${encodeURIComponent(svg)}`,
      width: 600,
      height: 800,
    })),
    reader: 'qwen/qwen3-8b',
    observations: [
      {
        id: 'ob-1',
        index: 1,
        page: 1,
        box: box(170),
        label: 'Batch',
        value: 'Second',
        confidence: 1,
        // Verified before the stored run (two hours ago) read it.
        verified: { by: 'Asha Rao', at: hoursAgo(2.1).toISOString() },
      },
      {
        id: 'ob-2',
        index: 2,
        page: 1,
        box: box(230),
        label: 'Ratio',
        value: '82.5',
        unit: '%',
        units: ['%'],
        confidence: 0.86,
      },
      {
        id: 'ob-3',
        index: 3,
        page: 1,
        box: box(290),
        label: 'Duration',
        value: '42',
        unit: 's',
        units: ['ms', 's', 'min', 'h'],
        confidence: 1,
      },
      {
        id: 'ob-4',
        index: 4,
        page: 2,
        box: box(170, 260, 170),
        label: 'Temperature',
        value: '21',
        unit: '°C',
        units: ['°C', '°F', 'K'],
        confidence: 0.74,
      },
      {
        id: 'ob-5',
        index: 5,
        page: 2,
        box: box(230, 260, 170),
        label: 'Checked on',
        value: '8 Oct 2026',
        confidence: 1,
      },
    ],
  },
];

/** Where the dropping run's connection is lost, once: just after the Analyst starts (event 7). */
const DROP_AFTER = 7;

type Folds = NonNullable<Receipt['folds']>;

const FOLDS: Folds = [
  {
    title: 'Full provenance',
    body: '| Figure | Source |\n| --- | --- |\n| 82.5 % | [2] |\n| 85 % limit | [1] |',
  },
  {
    title: 'Analyst — analysis · qwen/qwen3-8b',
    body: 'The second batch report gives a ratio of 82.5 % [2]; rule R2 sets the limit at 85 % [1]. The first batch has no ratio, so it is not assessed.',
  },
  {
    title: 'Challenger — verification — PASS · qwen/qwen3-1.7b',
    body: 'Every figure in the answer appears in the source it cites.',
  },
];

/** Every agent's output and a second try, so the details panel has each tab full. */
const DEMO_FOLDS: Folds = [
  {
    title: 'Full provenance',
    body: '| Figure | Source |\n| --- | --- |\n| 82.5 % | [2] |\n| 85 % limit | [1] |\n| First batch: no ratio | [3] |',
  },
  {
    title: 'Planner — plan · qwen/qwen3-8b',
    body: 'Find rule R2 and its limit, read both batch reports for CASE-0142, compare, then have the answer checked.',
  },
  {
    title: 'Reader — retrieval · qwen/qwen3-8b',
    body: 'Three passages: the rule [1], the second batch report [2] and the first batch report [3].',
  },
  FOLDS[1]!,
  {
    title: 'Author — draft · qwen/qwen3-8b',
    body: 'First draft said "about 83 %". Second draft gives the exact reading, 82.5 %, and the limit it is compared with.',
  },
  {
    title: 'Challenger — verification, try 1 — FAIL · qwen/qwen3-1.7b',
    body: 'The ratio is rounded without saying so.',
  },
  {
    title: 'Challenger — verification, try 2 — PASS · qwen/qwen3-1.7b',
    body: 'Every figure in the answer appears in the source it cites.',
  },
];

/** The replanned run with a third source, which the answer does not cite. */
function demo(): Step[] {
  const run = replanned();
  const analyst = run.findIndex(
    (step) => step.event.type === 'status' && step.event.stage === 'analyst',
  );
  return [
    ...run.slice(0, analyst),
    {
      after: 100,
      event: {
        type: 'source',
        source: {
          index: 3,
          title: 'CASE-0142 first batch report',
          passage: 'Ratio: not measured.',
        },
      },
    },
    ...run.slice(analyst),
  ];
}

/** The receipt's sealed record: neutral stand-ins for the pack, the classification and the ledger. */
const PACK = {
  name: 'Core',
  version: '1.0.0',
  hash: '3f9a21c07be4d8152c6a0d9e4b7f13a8c5e2d6f9a1b4c7e0d3f6a9b2c5e8d1f4',
};
/** The stored run's deliverable, on its receipt and on its case. */
const DELIVERABLE: FileInfo = {
  name: 'CASE-0142 answer.docx',
  kind: 'docx',
  size: 18_874,
  hash: '9c2e5b8f1a4d7c0e3b6f9a2d5c8e1b4f7a0d3c6e9b2f5a8d1c4e7b0a3d6f9c2e',
  classification: 'Internal',
  state: 'ready',
};

/** The stored run's assessment over its evidence, in the fixtures' neutral rules. */
const ASSESSMENTS: Assessment[] = [
  {
    runId: 'run-0142',
    pack: PACK,
    verdicts: [
      {
        rule: 'R2',
        type: 'band',
        parameter: 'Ratio',
        value: '82.5',
        unit: '%',
        observation: { evidenceId: 'ev-0142-2', index: 2 },
        limits: 'Up to 85 %',
        verdict: 'PASS',
        clause: '2.1',
        disposition: 'ACCEPT',
        definition: [
          'Up to 85 %: PASS, clause 2.1, ACCEPT',
          'Above 85 %: FAIL, clause 2.2, REJECT',
        ],
      },
      {
        rule: 'R3',
        type: 'band',
        parameter: 'Duration',
        value: '42',
        unit: 's',
        observation: { evidenceId: 'ev-0142-2', index: 3 },
        limits: 'Up to 40 s, 5 s tolerance',
        verdict: 'REVIEW',
        clause: '3.2',
        disposition: 'RECHECK',
        definition: [
          'Up to 40 s: PASS, clause 3.1, ACCEPT',
          'Up to 45 s: REVIEW, clause 3.2, RECHECK',
          'Otherwise: FAIL, clause 3.3, REJECT',
        ],
      },
      {
        rule: 'R4',
        type: 'expression',
        parameter: 'Temperature',
        value: '21',
        unit: '°C',
        observation: { evidenceId: 'ev-0142-2', index: 4 },
        limits: '15 to 25 °C',
        verdict: 'PASS',
        clause: '4.1',
        definition: [
          'value >= 15 °C and value <= 25 °C',
          'True: PASS, clause 4.1',
          'False: FAIL, clause 4.1',
        ],
      },
      {
        rule: 'R5',
        type: 'date',
        parameter: 'Checked on',
        value: '8 Oct 2026',
        observation: { evidenceId: 'ev-0142-2', index: 5 },
        limits: 'On or before the run date',
        verdict: 'PASS',
        clause: '5.1',
        definition: ['On or before the run date: PASS, clause 5.1', 'Otherwise: FAIL, clause 5.1'],
      },
      {
        rule: 'R6',
        type: 'presence',
        parameter: 'Signature',
        verdict: 'NO DATA',
        clause: '6.1',
        definition: ['Present: PASS, clause 6.1', 'Absent: FAIL, clause 6.1', 'Not read: NO DATA'],
      },
    ],
    calculations: [
      {
        name: 'Margin to the limit',
        inputs: [
          { name: 'Ratio', value: '82.5', unit: '%' },
          { name: 'Limit', value: '85', unit: '%' },
        ],
        steps: ['margin = limit − ratio', 'margin = 85 % − 82.5 %', 'margin = 2.5 %'],
        output: { value: '2.5', unit: '%' },
      },
      {
        name: 'Duration in minutes',
        inputs: [{ name: 'Duration', value: '42', unit: 's' }],
        steps: ['minutes = duration ÷ 60 s/min', 'minutes = 42 s ÷ 60 s/min', 'minutes = 0.7 min'],
        output: { value: '0.7', unit: 'min' },
      },
    ],
    authority: {
      rule: 'R7',
      parameter: 'Batch size',
      value: '1,200',
      unit: 'units',
      row: 'Up to 10,000 units: Approver',
      clause: '7.2',
      role: 'Approver',
    },
  },
];

/** The cases, among them the stored run's, in the pack's word "Case"; times follow its clock. */
const CASES: CaseList = {
  subject: { one: 'Case', many: 'Cases' },
  cases: [
    {
      id: 'case-0143',
      identifier: 'CASE-0143',
      type: 'Batch',
      pack: { name: PACK.name, version: PACK.version },
      awaiting: true,
      activity: hoursAgo(0.5).toISOString(),
    },
    {
      id: 'case-0142',
      identifier: 'CASE-0142',
      type: 'Batch',
      pack: { name: PACK.name, version: PACK.version },
      verdict: 'REVIEW',
      awaiting: false,
      activity: hoursAgo(1.98).toISOString(),
    },
    {
      id: 'case-0141',
      identifier: 'CASE-0141',
      type: 'Batch',
      pack: { name: PACK.name, version: PACK.version },
      verdict: 'PASS',
      awaiting: false,
      activity: hoursAgo(72).toISOString(),
    },
  ],
};

/** What each case holds beyond its line in the list; CASE-0142 has the stored run and its evidence. */
const CASE_DETAIL: Record<
  string,
  Pick<Case, 'attributes' | 'timeline' | 'evidence' | 'runs' | 'observations' | 'deliverables'>
> = {
  'case-0142': {
    attributes: [
      { label: 'Batch', value: 'Second' },
      { label: 'Line', value: '2' },
    ],
    timeline: [
      {
        at: hoursAgo(1.98).toISOString(),
        kind: 'approval',
        text: 'Released by Asha Rao',
        runId: 'run-0142',
      },
      {
        at: hoursAgo(1.99).toISOString(),
        kind: 'verdict',
        text: 'R3 · Duration: REVIEW, clause 3.2',
        runId: 'run-0142',
      },
      {
        at: hoursAgo(2).toISOString(),
        kind: 'run',
        text: 'Asked: Is R2 · Ratio within the limit for CASE-0142?',
        runId: 'run-0142',
      },
      {
        at: hoursAgo(2.25).toISOString(),
        kind: 'evidence',
        text: 'Added CASE-0142 second batch report',
        evidenceId: 'ev-0142-2',
      },
    ],
    evidence: EVIDENCE.map((one) => ({
      id: one.id,
      name: one.name,
      kind: one.kind,
      pages: one.pages.length,
      observations: one.observations.length,
    })),
    runs: [
      {
        id: 'run-0142',
        question: 'Is R2 · Ratio within the limit for CASE-0142?',
        outcome: 'released',
        at: hoursAgo(2).toISOString(),
      },
    ],
    // What was read, joined with the verdict each observation got.
    observations: EVIDENCE.flatMap((evidence) =>
      evidence.observations.map((one) => {
        const judged = ASSESSMENTS[0]?.verdicts.find(
          (verdict) =>
            verdict.observation?.evidenceId === evidence.id &&
            verdict.observation.index === one.index,
        );
        return {
          evidenceId: evidence.id,
          index: one.index,
          parameter: one.label,
          value: one.value,
          unit: one.unit,
          rule: judged?.rule,
          verdict: judged?.verdict,
        };
      }),
    ),
    deliverables: [DELIVERABLE],
  },
  'case-0141': {
    attributes: [{ label: 'Batch', value: 'First' }],
    timeline: [],
    evidence: [],
    runs: [],
    observations: [],
    deliverables: [],
  },
  'case-0143': {
    attributes: [{ label: 'Batch', value: 'Third' }],
    timeline: [],
    evidence: [],
    runs: [],
    observations: [],
    deliverables: [],
  },
};

/** Each pack's hash, and Core's previous version's; Core's own is the receipt's (PACK). */
type Unhashed = Omit<LedgerRecord, 'prev' | 'hash' | 'sealed' | 'group'>;
// The hash of the entry before the ones shown, and the entry the latest checkpoint signed.
const CHAIN_BEFORE = 'e28e8eb868167d9677c1b37c9067e7efcecef7e60b1a13a75ef5308c96d84f45';
const SIGNED = 1038;
/**
 * The ledger's latest entries before this source's own (docs/architecture/ledger.md): sign-ins,
 * the stored run's evidence and answer written, an account created, a checkpoint signing 1038, and
 * the stored run's decision at 1042. Only entry types the ledger documents; hashed when listed.
 */
const CHAIN_SEED: Unhashed[] = [
  {
    seq: 1035,
    at: hoursAgo(2.6).toISOString(),
    type: 'identity.signin.success',
    actor: 'Asha Rao',
    refs: { user: 'u-asha' },
  },
  {
    seq: 1036,
    at: hoursAgo(2.5).toISOString(),
    type: 'file.write',
    actor: 'Asha Rao',
    case: 'case-0142',
    outputs: '57f7cfecf3df14eea2cd3119342367a2fcc044f0b962ee7b0709c6df81b87719',
    refs: { file: 'ev-0142-1', size: '412308', content_type: 'image/png' },
  },
  {
    seq: 1037,
    at: hoursAgo(2.45).toISOString(),
    type: 'file.write',
    actor: 'Asha Rao',
    case: 'case-0142',
    outputs: '8befbcfca4d8c3318862f17ae9ebbe56e4ef5f494d6caef6cee4750a57522bf3',
    refs: { file: 'ev-0142-2', size: '398114', content_type: 'image/png' },
  },
  {
    seq: 1038,
    at: hoursAgo(2.4).toISOString(),
    type: 'identity.user.create',
    actor: 'Asha Rao',
    refs: { user: 'u-admin', roles: 'Admin' },
  },
  {
    seq: 1039,
    at: hoursAgo(2.3).toISOString(),
    type: 'checkpoint',
    actor: 'system',
    // A plainly fake key id: a random-looking one reads as a secret to the secrets scan (ADR-0047).
    refs: { seq: '1038', key: '4ce0'.repeat(16) },
  },
  {
    seq: 1040,
    at: hoursAgo(2.05).toISOString(),
    type: 'identity.signin.success',
    actor: 'Asha Rao',
    refs: { user: 'u-asha' },
  },
  {
    seq: 1041,
    at: hoursAgo(2).toISOString(),
    type: 'file.write',
    actor: 'system',
    run: 'run-0142',
    case: 'case-0142',
    outputs: DELIVERABLE.hash,
    refs: {
      file: 'deliverable-0142',
      size: String(DELIVERABLE.size),
      content_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    },
  },
  {
    seq: 1042,
    at: hoursAgo(1.99).toISOString(),
    type: 'approval.decision',
    actor: 'Asha Rao',
    run: 'run-0142',
    case: 'case-0142',
    refs: { outcome: 'released' },
  },
];

// Core's rules as Pack Studio shows them: the stored run's rules, with R2's and R3's bands as
// their limits say ("Up to 85 %"; "Up to 40 s, 5 s tolerance"). The others aren't edited in v1.
const BANDS: Record<string, { unit: string; bands: StudioRule['bands'] }> = {
  R2: {
    unit: '%',
    bands: [
      { upTo: 85, verdict: 'PASS', clause: '2.1', disposition: 'ACCEPT' },
      { verdict: 'FAIL', clause: '2.1' },
    ],
  },
  R3: {
    unit: 's',
    bands: [
      { upTo: 40, verdict: 'PASS', clause: '3.2' },
      { upTo: 45, verdict: 'REVIEW', clause: '3.2', disposition: 'RECHECK' },
      { verdict: 'FAIL', clause: '3.2' },
    ],
  },
};
// Core's tests, all passing at the signed limits.
const CORE_TESTS: { id: string; name: string; rule: string; value: number; expect: BandVerdict }[] =
  [
    { id: 'T1', name: 'R2 passes at 80 %', rule: 'R2', value: 80, expect: 'PASS' },
    { id: 'T2', name: 'R2 passes at its limit, 85 %', rule: 'R2', value: 85, expect: 'PASS' },
    { id: 'T3', name: 'R2 fails at 95 %', rule: 'R2', value: 95, expect: 'FAIL' },
    { id: 'T4', name: 'R3 passes at 38 s', rule: 'R3', value: 38, expect: 'PASS' },
    { id: 'T5', name: 'R3 is reviewed at 43 s', rule: 'R3', value: 43, expect: 'REVIEW' },
    { id: 'T6', name: 'R3 fails at 50 s', rule: 'R3', value: 50, expect: 'FAIL' },
  ];
const studioRules = (): StudioRule[] =>
  (ASSESSMENTS[0]?.verdicts ?? []).map((one) => ({
    id: one.rule,
    parameter: one.parameter,
    type: one.type,
    limits: one.limits ?? '',
    ...structuredClone(BANDS[one.rule] ?? {}),
  }));
// A band rule's verdict for a value: the first band whose limit the value is within.
const verdictOf = (rule: StudioRule | undefined, value: number): BandVerdict =>
  rule?.bands?.find((band) => band.upTo === undefined || value <= band.upTo)?.verdict ?? 'FAIL';

// Each entry type's group (Appendix B), given with the entry rather than stored in it.
const groupOf = (type: string): LedgerGroup =>
  type.startsWith('file.') || type === 'export'
    ? 'evidence'
    : type === 'approval.decision'
      ? 'sign-off'
      : type.startsWith('pack.')
        ? 'packs'
        : type.startsWith('skill.')
          ? 'skills'
          : 'administration';

// The ledger's hash (ledger.md): SHA-256 in hex of the fields as JSON with sorted keys.
const sortedKeys = (value: unknown): unknown =>
  value !== null && typeof value === 'object'
    ? Object.fromEntries(
        Object.entries(value)
          .sort(([a], [b]) => (a < b ? -1 : 1))
          .map(([key, inner]) => [key, sortedKeys(inner)]),
      )
    : value;
const sha256 = async (content: string | ArrayBuffer) => {
  const bytes = typeof content === 'string' ? new TextEncoder().encode(content) : content;
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, '0')).join('');
};

const PACK_HASHES: Record<string, string> = {
  core: PACK.hash,
  previous: 'a07c3e91d25b4f86c1e0937ab45d2c8f6e19b70d34a8c52e9f1b6d03c7a4e82b',
  'batch-checks': '5e2b9c04a7f13d68e0b4c91f2a7d36e8b5c0f9142d6a3e7b80c1f45d9a2e63b7',
  'document-checks': 'c39d1a76e04b25f8a9c3d6e17b2f40a85d93c6e1f07b4a28c5e9d03b6f1a74e2',
  'dimension-checks': '8f4a2d61c9e03b75a1d8f46c2e9b03a7d5f16c84e2b9a07d3c6f15e8a04b29d6',
};

/** The installed packs: Core active, one ready, one without its approver, one failing a test. */
const PACKS: Pack[] = [
  {
    id: 'core',
    title: 'Core',
    vocabulary: { subject: { one: 'Case', many: 'Cases' } },
    kind: 'cross-sector',
    version: PACK.version,
    tier: 1,
    signatures: { author: '4CE', approver: 'Asha Rao' },
    tests: { passed: 6, failed: [] },
    active: true,
    dependencies: [],
  },
  {
    id: 'batch-checks',
    title: 'Batch checks',
    vocabulary: {
      subject: { one: 'Batch', many: 'Batches' },
      roles: { reviewer: 'Release reviewer' },
    },
    kind: 'sector',
    version: '0.3.0',
    tier: 2,
    signatures: { author: 'Example Labs', approver: 'Asha Rao' },
    tests: { passed: 18, failed: [] },
    active: false,
    dependencies: ['core'],
  },
  {
    id: 'document-checks',
    title: 'Document checks',
    vocabulary: {
      subject: { one: 'Document', many: 'Documents' },
      roles: { reviewer: 'Document checker' },
    },
    kind: 'sector',
    version: '0.1.0',
    tier: 2,
    signatures: { author: 'Example Labs' },
    tests: { passed: 9, failed: [] },
    active: false,
    dependencies: ['core'],
  },
  {
    id: 'dimension-checks',
    title: 'Dimension checks',
    vocabulary: { subject: { one: 'Part', many: 'Parts' }, roles: { reviewer: 'Part checker' } },
    kind: 'cross-sector',
    version: '0.2.1',
    tier: 3,
    signatures: { author: 'Example Labs', approver: 'Asha Rao' },
    tests: { passed: 11, failed: ['T3 · a limit with no unit'] },
    active: false,
    dependencies: ['core'],
  },
];

/** A pack as a run's receipt and assessment name it: its name, version and hash. */
const sealedPack = ({ title, version, id }: Pack) => ({
  name: title,
  version,
  hash: PACK_HASHES[id] ?? PACK.hash,
});

/** A pack as its runs name it: its name and version, and its names for the roles it renames. */
const runPack = ({ title, version, vocabulary }: Pack): RunPack => ({
  name: title,
  version,
  ...(vocabulary.roles ? { roles: vocabulary.roles } : {}),
});

const ROUTING: NonNullable<Receipt['routing']> = [
  { role: 'planner', model: 'qwen/qwen3-8b' },
  { role: 'reader', model: 'qwen/qwen3-8b' },
  { role: 'analyst', model: 'qwen/qwen3-8b' },
  { role: 'author', model: 'qwen/qwen3-8b' },
  { role: 'challenger', model: 'qwen/qwen3-1.7b' },
];

/** The decision, the receipt and the end, after a run's `seconds` of the agents' work. */
function closing(
  outcome: 'released' | 'withheld',
  by: string,
  { seconds, folds = FOLDS, sources = 2, reason, pack = PACK }: Closing,
): Step[] {
  return [
    { after: 300, event: { type: 'decision', outcome, by, ...(reason ? { reason } : {}) } },
    {
      after: 200,
      event: {
        type: 'receipt',
        receipt: {
          fingerprint: '0604685d984d94b44870bea051662d5c981671e220f8073eae5ab3c26543b5f7',
          model: 'qwen/qwen3-8b',
          seconds,
          sources,
          signedBy: by,
          externalCalls: 0,
          folds,
          classification: 'Internal',
          pack,
          routing: ROUTING,
          skills: [],
          ledger: 1042,
          deliverables: [DELIVERABLE],
        },
      },
    },
    { after: 100, event: { type: 'done' } },
  ];
}

interface Closing {
  seconds: number;
  folds?: Folds;
  sources?: number;
  reason?: string;
  /** The pack the run was asked under; the stored runs used Core. */
  pack?: NonNullable<Receipt['pack']>;
}

/** The agents' working time, in seconds, as the status line and the receipt both give it. */
const working = (events: StreamEvent[]) => deriveRun(events, true, 0).workingMs / 1000;

/** A finished, released run (`run-<key>`) stored with a chat, as a reloaded chat comes back. */
function storedRun(
  key: string,
  question: string,
  at: Date,
  run = script(),
  folds = FOLDS,
  sources = 2,
) {
  let time = at.getTime();
  const stamp = (steps: Step[]) =>
    steps.map((step): StreamEvent => {
      time += step.after;
      return { ...step.event, at: time };
    });
  const played = stamp(run);
  const seconds = working(played);
  const events: RunEvent[] = [
    ...played,
    ...stamp(closing('released', 'Asha Rao', { seconds, folds, sources })),
  ].map((event, index) => ({ ...event, seq: index + 1 }));
  const text = events.flatMap((event) => (event.type === 'delta' ? [event.text] : [])).join('');
  return [
    { id: `m-${key}-q`, role: 'user' as const, text: question, at },
    {
      id: `m-${key}-a`,
      role: 'response' as const,
      text,
      at,
      runId: `run-${key}`,
      events,
      finished: true,
    },
  ];
}

const CHATS: Chat[] = [
  {
    id: 'c-demo',
    title: 'Details demo: R2 · Ratio for CASE-0142, second try',
    updated: hoursAgo(1),
    outcome: 'released',
    messages: storedRun(
      'demo',
      'Is R2 · Ratio within the limit for CASE-0142? Check both batches.',
      hoursAgo(1),
      demo(),
      DEMO_FOLDS,
      3,
    ),
  },
  {
    id: 'c-0142',
    title: 'Is R2 · Ratio within the limit for CASE-0142?',
    updated: hoursAgo(2),
    outcome: 'released',
    messages: storedRun('0142', 'Is R2 · Ratio within the limit for CASE-0142?', hoursAgo(2)),
  },
  {
    id: 'c-0143',
    title: 'Review the duration readings for CASE-0143',
    updated: hoursAgo(30),
    outcome: 'released',
    messages: [],
  },
  {
    id: 'c-0139',
    title: 'Cost of the second batch against R4',
    updated: hoursAgo(4 * 24),
    outcome: 'released',
    messages: [],
  },
  {
    id: 'c-0131',
    title: 'Draft an approval note for CASE-0131',
    updated: hoursAgo(12 * 24),
    outcome: 'released',
    messages: [],
  },
  {
    id: 'c-hi',
    title: 'hi',
    updated: hoursAgo(21 * 24),
    outcome: 'direct',
    messages: [
      { id: 'm-hi-1', role: 'user', text: 'hi', at: hoursAgo(21 * 24) },
      {
        id: 'm-hi-2',
        role: 'response',
        text: 'Hello. What can I help you with?',
        at: hoursAgo(21 * 24),
        finished: true,
        direct: { status: 'Answered directly', model: 'qwen/qwen3-1.7b', seconds: 7.9 },
      },
    ],
  },
  {
    id: 'c-0120',
    title: 'Audit this deployment for sovereignty',
    updated: hoursAgo(40 * 24),
    outcome: 'released',
    messages: [],
  },
];

/** `pace` scales every wait: 1 is real time, 0 replays at once (tests). */
// Stand-ins sized like the capture account's workspace on the running app (3 base models, 7
// tools), with neutral names.
const BASE_MODELS: WorkspaceItem[] = [
  { id: '4ce-tony', name: '4CE / TONY (Orchestrator)' },
  { id: 'qwen/qwen3-vl-4b', name: 'qwen/qwen3-vl-4b' },
  { id: 'qwen/qwen3-1.7b', name: 'qwen/qwen3-1.7b' },
];
// The capture account's seven tools, a month old, with neutral descriptions.
const tools = (): Tool[] =>
  [
    [
      'Sovereignty Check',
      'Audits live configuration for anything that could send data off-premise.',
    ],
    [
      'Threshold Check',
      'Assesses readings against set thresholds and cites the clause that decided each.',
    ],
    ['Engineering Calculations', 'Works rates, intervals and margins in code, every step shown.'],
    [
      'Workspace Files',
      'Reads and writes files in one workspace folder, keeping earlier versions; every access audited.',
    ],
    [
      'Spreadsheets',
      'Reads workbooks with their formulas and writes changes to a copy as live formulas; never the source.',
    ],
    ['Sovereign Sandbox', 'Runs Python in a disposable, network-disabled container.'],
    ['Deliverables', 'Produces formatted .docx deliverables from agent output.'],
  ].map(([name, description], index) => ({
    id: name.toLowerCase().replace(/ /g, '_'),
    name: `4CE ${name}`,
    description,
    version: '0.1.0',
    content: `"""\ntitle: 4CE ${name}\nversion: 0.1.0\n"""\n\nclass Tools:\n    pass\n`,
    updated: new Date(Date.now() - (35 + index) * 86_400_000),
    owner: { name: '4CE Administrator', email: 'admin@example.test' },
    writable: true,
  }));

// What a collection accepts (web-screens.md, /knowledge/[collectionId]), until the server says.
const LIMITS: UploadLimits = {
  kinds: ['pdf', 'docx', 'xlsx', 'pptx', 'txt', 'md', 'csv'],
  maxBytes: 50 * 1024 * 1024,
};
// The middle of the EICAR test file, the industry's harmless stand-in for malware, which the fake's
// scan hook flags. Only this part is written here, so no scanner takes this file for the test file.
const SCAN_FLAG = 'EICAR-STANDARD-ANTIVIRUS-TEST-FILE';
// The binary kinds start with their format's header; the others must hold some text.
const HEADERS: Record<string, string> = { pdf: '%PDF-', docx: 'PK', xlsx: 'PK', pptx: 'PK' };
// The collections answers draw on, two months old: the batch reports the stored run cites, and the
// plant notes the capture account kept. Each document's hash is worked out from its stand-in text
// when the source starts, never written down.
const COLLECTIONS = [
  {
    id: 'batch-reports',
    name: 'Batch reports',
    description: 'The batch reports the checks read their measurements from.',
    owner: { id: 'u-admin', name: '4CE Administrator' },
  },
  {
    id: 'plant-notes',
    name: 'Plant notes',
    description: 'Standard operating procedures and reference readings for rotating equipment.',
    owner: { id: 'u-asha', name: 'Asha Rao' },
  },
];
const COLLECTION_DOCUMENTS: [collection: string, name: string, size: number, text: string][] = [
  ['batch-reports', 'CASE-0142 first batch report.pdf', 184_320, '%PDF-1.7 Ratio: not measured.'],
  [
    'batch-reports',
    'CASE-0142 second batch report.pdf',
    191_488,
    '%PDF-1.7 Measured ratio: 82.5 %.',
  ],
  [
    'plant-notes',
    'MEC-014_readings_unit-101B.txt',
    2048,
    'Bearing temperature readings for unit 101B.',
  ],
  ['plant-notes', 'MEC-014_notes.txt', 1331, 'Notes on the unit 101B readings.'],
];
// The installed skills (WP-SK-05): two built-in, a third-party draft that runs a script and reaches
// the network, so it needs two approvers, and one the organisation added, now disabled. Each is in
// the open skill format with 4CE's own block (§7.27). What a skill is and asks for is read from its
// files by the installer's own checks, its scripts are its code files, and its hash is worked out.
const SKILL_SEED: {
  source: SkillSource;
  status: SkillStatus;
  scope?: SkillScope;
  approvals: { id: string; name: string }[];
  installedBy: string;
  daysAgo: number;
  files: SkillFile[];
  tests: SkillDetail['tests'];
}[] = [
  {
    source: 'built-in',
    status: 'approved',
    scope: 'organisation',
    approvals: [{ id: 'u-admin', name: '4CE Administrator' }],
    installedBy: '4CE Administrator',
    daysAgo: 90,
    files: [
      {
        path: 'SKILL.md',
        text: `---
name: cite-sources
description: Answers from the documents a person may read, citing each one.
version: 1.0.0
4ce:
  permissions:
    collections: read
---

# Cite sources

Answer only from the collections the person may read. After each statement, cite the document it came from. When no document supports an answer, say so.
`,
      },
    ],
    tests: [{ name: 'Cites each statement', passed: true }],
  },
  {
    source: 'built-in',
    status: 'approved',
    scope: 'organisation',
    approvals: [{ id: 'u-admin', name: '4CE Administrator' }],
    installedBy: '4CE Administrator',
    daysAgo: 90,
    files: [
      {
        path: 'SKILL.md',
        text: `---
name: summarise-document
description: A short summary of one document, its numbers kept as written.
version: 1.0.0
4ce:
  permissions:
    collections: read
---

# Summarise a document

Summarise the document in five lines or fewer. Keep every number, unit and date as the document writes them.
`,
      },
    ],
    tests: [{ name: 'Keeps numbers as written', passed: true }],
  },
  {
    source: 'third-party',
    status: 'draft',
    approvals: [],
    installedBy: 'Asha Rao',
    daysAgo: 2,
    files: [
      {
        path: 'SKILL.md',
        text: `---
name: reference-lookup
description: Fetches a reference value from a published table.
version: 0.3.0
license: MIT
4ce:
  permissions:
    scripts: true
    network: data.example.org
---

# Look up reference data

Run \`scripts/lookup.py\` with a value's name to fetch its reference value from data.example.org.
`,
      },
      {
        path: 'scripts/lookup.py',
        text: '# Prints the reference value for the name it is given.\nimport sys\n\nprint(sys.argv[1])\n',
      },
    ],
    tests: [{ name: 'Finds a value by its name', passed: true }],
  },
  {
    source: 'organisation',
    status: 'disabled',
    scope: 'organisation',
    approvals: [{ id: 'u-admin', name: '4CE Administrator' }],
    installedBy: '4CE Administrator',
    daysAgo: 30,
    files: [
      {
        path: 'SKILL.md',
        text: `---
name: weekly-summary
description: A summary of the week's decided runs, by case.
version: 1.1.0
4ce:
  permissions:
    packs: core
---

# Weekly summary

List the week's decided runs by case, each with its outcome and who decided it.
`,
      },
    ],
    tests: [{ name: 'Groups runs by case', passed: true }],
  },
];

/** A year and a half of usage ending today, with a few active days near the end: 12 messages
 * over 6 chats, all with the orchestrator, peaking at 27.3k tokens; the longest streak is 2. */
function usage(today = new Date()): Usage {
  const active: Record<number, [messages: number, chats: number, tokens: number]> = {
    40: [2, 1, 27_300],
    33: [4, 2, 8_000],
    26: [2, 1, 6_000],
    25: [2, 1, 5_000],
    19: [2, 1, 3_900],
  };
  const start = Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate());
  const daily: UsageDay[] = Array.from({ length: 548 }, (_, index) => {
    const ago = 547 - index;
    const [messages, chats, tokens] = active[ago] ?? [0, 0, 0];
    const models: Record<string, number> = messages ? { '4ce-tony': messages } : {};
    return {
      date: new Date(start - ago * 86_400_000).toISOString().slice(0, 10),
      messages,
      chats,
      tokens,
      models,
    };
  });
  const add = (a: UsageDay, b: UsageDay): UsageDay => ({
    date: a.date,
    messages: a.messages + b.messages,
    chats: a.chats + b.chats,
    tokens: a.tokens + b.tokens,
    models: Object.fromEntries(
      [...new Set([...Object.keys(a.models), ...Object.keys(b.models)])].map((id) => [
        id,
        (a.models[id] ?? 0) + (b.models[id] ?? 0),
      ]),
    ),
  });
  const weeks = new Map<string, UsageDay>();
  for (const day of daily) {
    const date = new Date(`${day.date}T00:00:00Z`);
    date.setUTCDate(date.getUTCDate() - ((date.getUTCDay() + 6) % 7));
    const monday = date.toISOString().slice(0, 10);
    const week = weeks.get(monday);
    weeks.set(monday, week ? add(week, day) : { ...day, date: monday });
  }
  const cumulative: UsageDay[] = [];
  for (const day of daily) {
    const before = cumulative.at(-1);
    cumulative.push(before ? { ...add(before, day), date: day.date } : day);
  }
  return {
    totals: {
      lifetimeTokens: 50_200,
      peakDailyTokens: 27_300,
      longestChatSeconds: 0,
      currentStreak: 0,
      longestStreak: 2,
      totalChats: 6,
      modelsUsed: 1,
      messages: 12,
      userMessages: 6,
      assistantMessages: 6,
    },
    daily,
    weekly: [...weeks.values()],
    cumulative,
    insights: {
      averageTokensPerChat: 8_367,
      averageMessagesPerActiveDay: 2.4,
      userMessageShare: 50,
      assistantMessageShare: 50,
    },
    topModels: [{ id: '4ce-tony', messages: 6, tokens: 50_200 }],
    topTools: [],
  };
}

/** Elo ratings from feedback, as a pairwise comparison per record (K 32, starting at 1000). */
function standings(feedback: Feedback[]): LeaderboardEntry[] {
  const board = new Map<string, LeaderboardEntry & { counts: Map<string, number> }>();
  const entry = (modelId: string) => {
    const found = board.get(modelId) ?? {
      modelId,
      rating: 1000,
      won: 0,
      lost: 0,
      tags: [],
      counts: new Map<string, number>(),
    };
    board.set(modelId, found);
    return found;
  };
  for (const one of [...feedback].sort((a, b) => a.created.getTime() - b.created.getTime())) {
    const model = entry(one.modelId);
    for (const tag of one.tags) model.counts.set(tag, (model.counts.get(tag) ?? 0) + 1);
    if (one.result === 0) continue;
    for (const other of one.siblings.map(entry)) {
      const [winner, loser] = one.result === 1 ? [model, other] : [other, model];
      const expected = 1 / (1 + 10 ** ((loser.rating - winner.rating) / 400));
      winner.rating += 32 * (1 - expected);
      loser.rating -= 32 * (1 - expected);
      winner.won += 1;
      loser.lost += 1;
    }
  }
  return [...board.values()].map(({ counts, ...rest }) => ({
    ...rest,
    rating: Math.round(rest.rating),
    tags: [...counts].map(([tag, count]) => ({ tag, count })).sort((a, b) => b.count - a.count),
  }));
}

const NOTICES_UNAVAILABLE = "Couldn't load the third-party notices.";
const NOTICES_MALFORMED = "The third-party notices list is malformed, so it isn't shown.";

/** An entry of the build's notices list. The page shows its source as a link, so only https. */
function isNotice(value: unknown): value is Notice {
  if (typeof value !== 'object' || value === null) return false;
  const entry: Record<string, unknown> = { ...value };
  const optional = (key: string) => entry[key] === undefined || typeof entry[key] === 'string';
  return (
    typeof entry.name === 'string' &&
    typeof entry.version === 'string' &&
    typeof entry.text === 'string' &&
    (entry.use === 'imported' || entry.use === 'service') &&
    optional('licence') &&
    optional('image') &&
    (entry.source === undefined ||
      (typeof entry.source === 'string' && entry.source.startsWith('https://')))
  );
}

export function createFakeSource({
  pace = 1,
  feedback: seeded = [],
  roles: known,
}: {
  pace?: number;
  feedback?: Feedback[];
  /** The signed-in person's access roles, where a server knows them; else this source's own. */
  roles?: () => Promise<AccessRole[]>;
} = {}): DataSource {
  const models: WorkspaceModel[] = [];
  const prompts: Prompt[] = [];
  let settings: UserSettings = {};
  let memories: Memory[] = [];
  let profile: Omit<Profile, 'name'> = { avatar: { kind: 'default' }, variables: {} };
  // This source's own copy, so bulk changes stay with it.
  let chats: Chat[] = [...CHATS];
  const archived = new Set<string>();
  // The run store, as the server keeps it (ADR-0035 §3): the stored chats' finished runs, then
  // each run asked here. A run plays on whether anyone follows it or not.
  type Kept = Run & {
    wake: (() => void)[];
    stop: AbortController;
    decided?: boolean;
    drop?: number;
    /** Who asked, for the approval queue. */
    by?: { id: string; name: string };
    /** The pack it was asked under, for the approval queue and the receipt. */
    pack: Pack;
    gate?: Gate;
  };
  const runs = new Map<string, Kept>();
  // This source's own packs, and the last ledger entry written (the stored run's is 1042).
  const packs = structuredClone(PACKS);
  let workingId = 'core';
  const workingPack = () => packs.find((one) => one.id === workingId) ?? packs[0];
  // A run keeps the working pack it was asked under; the stored runs were asked under Core.
  const keep = (run: Run): Kept => ({
    ...run,
    wake: [],
    stop: new AbortController(),
    pack: workingPack(),
  });
  let lastEntry = 1042;
  // This source's own copy of the evidence, so a verification lasts until the page reloads.
  const evidence = structuredClone(EVIDENCE);
  const observation = (evidenceId: string, observationId: string) => {
    const found = evidence
      .find((one) => one.id === evidenceId)
      ?.observations.find((one) => one.id === observationId);
    if (!found) throw new Error('That observation was not found.');
    return found;
  };
  for (const chat of CHATS)
    chat.messages.forEach((message, index) => {
      if (message.runId && message.events)
        runs.set(
          message.runId,
          keep({
            id: message.runId,
            chatId: chat.id,
            question: chat.messages[index - 1]?.text ?? '',
            events: message.events,
            finished: true,
          }),
        );
    });
  const append = (run: Kept, event: Unstamped) => {
    run.events.push({ ...event, at: Date.now(), seq: run.events.length + 1 });
    if (ends(event)) run.finished = true;
    for (const wake of run.wake.splice(0)) wake();
  };
  // Plays steps at this source's pace; cancelling stops it between steps.
  const play = async (run: Kept, steps: Step[]) => {
    for (const step of steps) {
      await sleep(step.after * pace, run.stop.signal);
      if (run.finished) return;
      append(run, step.event);
    }
  };
  // An answer as far as its run has got: the events so far, their text, and whether it ended.
  const answered = (message: Message): Message => {
    const run = message.runId ? runs.get(message.runId) : undefined;
    if (!run) return message;
    const events = [...run.events];
    const text = events.flatMap((event) => (event.type === 'delta' ? [event.text] : [])).join('');
    return { ...message, text, events, finished: run.finished };
  };
  // Settles at the run's next event, or when the signal aborts.
  const changed = (run: Kept, signal?: AbortSignal) =>
    new Promise<void>((resolve) => {
      const done = () => {
        signal?.removeEventListener('abort', done);
        resolve();
      };
      run.wake.push(done);
      signal?.addEventListener('abort', done, { once: true });
    });
  // Each change is a tick later than the last, so newest-first order holds within one millisecond.
  let clock = 0;
  const stamp = () => new Date((clock = Math.max(clock + 1, Date.now())));
  const toolList = tools();
  const tool = (id: string) => toolList.find((one) => one.id === id);
  const versions = new Map<string, PromptVersion[]>();
  const author = () => ({ name: user?.name ?? 'Deleted User' });
  const prompt = (id: string) => prompts.find((one) => one.id === id);
  // The session lives in memory only. Passwords are accepted and dropped: nothing checks, keeps
  // or forwards them.
  // A demo person is signed in from the start, so local work opens straight into the app.
  let user: User | undefined = {
    id: 'u-asha',
    name: 'Asha Rao',
    email: 'asha@example.org',
    role: 'admin',
  };
  let hasAccount = true;
  // Other people with accounts, the rest of the signed-in person's own record (when they joined,
  // their picture), people deleted this session (for Undo) and the admin ledger. Passwords given
  // to addUser or updateUser are dropped.
  let own: Pick<AdminUser, 'created' | 'avatar'> = { created: new Date(2026, 10, 3) };
  let people: AdminUser[] = [
    {
      id: 'u-admin',
      name: '4CE Administrator',
      email: 'admin@4ce.local',
      role: 'admin',
      created: new Date(2026, 8, 20),
      lastActive: new Date(),
    },
  ];
  const deleted = new Map<string, AdminUser>();
  let groups: Group[] = [];
  const deletedGroups = new Map<string, Group>();
  let defaultPermissions: StoredPermissions = {};
  let feedback: Feedback[] = structuredClone(seeded);
  // The orchestrator pipe the capture account shows, with a short stand-in body.
  const functions: ServerFunction[] = [
    {
      id: 'orchestrator',
      name: '4CE Orchestrator',
      type: 'pipe',
      version: '0.1.0',
      description:
        'TONY routes, FRIDAY grounds, JARVIS executes, ULTRON verifies, a human approves.',
      content: `"""\ntitle: 4CE Orchestrator\nversion: 0.1.0\n"""\n\n\nclass Pipe:\n    def pipe(self, body: dict) -> str:\n        return "The 4CE server runs the six roles."\n`,
      enabled: true,
      updated: new Date(Date.now() - 32 * 86_400_000),
      owner: { name: '4CE Administrator', email: 'admin@4ce.local' },
    },
  ];
  const deletedFeedback = new Map<string, Feedback>();
  const adminSettings = new Map<string, Record<string, unknown>>();
  let notes: Note[] = [];
  let automations: Automation[] = [];
  const deletedAutomations = new Map<string, Automation>();
  let calendars: Calendar[] = [{ id: 'personal', name: 'Personal', color: 'blue' }];
  let events: CalendarEvent[] = [];
  const deletedEvents = new Map<string, CalendarEvent>();
  // One seeded channel with a short exchange, so the channel screen has something to show.
  let channels: Channel[] = [
    { id: 'general', name: 'general', description: 'Everyone', members: ['u-admin', 'u-asha'] },
  ];
  const minutesAgo = (minutes: number) => new Date(Date.now() - minutes * 60_000);
  let channelMessages: ChannelMessage[] = [
    {
      id: 'cm-1',
      channelId: 'general',
      userId: 'u-admin',
      userName: '4CE Administrator',
      content: 'Welcome to the general channel.',
      at: minutesAgo(90),
      pinned: true,
      edited: false,
      reactions: {},
    },
    {
      id: 'cm-2',
      channelId: 'general',
      userId: 'u-admin',
      userName: '4CE Administrator',
      content: 'Share questions for the team here.',
      at: minutesAgo(88),
      pinned: false,
      edited: false,
      reactions: { '👍': ['u-asha'] },
    },
  ];
  const deletedNotes = new Map<string, Note>();
  const ledger: LedgerEntry[] = [];
  const record = (action: string, target: string) =>
    ledger.unshift({ at: new Date(), by: user?.email ?? '', action, target });
  // This source's own chain: the seeded entries, then each one it writes (a pack activated, a
  // person's access changed), numbered after the last.
  const chain: Unhashed[] = structuredClone(CHAIN_SEED);
  const write = (
    type: string,
    refs: Record<string, string>,
    more: Pick<Unhashed, 'run' | 'outputs'> = {},
  ) => {
    lastEntry += 1;
    chain.push({
      seq: lastEntry,
      at: new Date().toISOString(),
      type,
      actor: user?.name ?? 'system',
      refs,
      ...more,
    });
    return lastEntry;
  };
  // The chain hashed as the ledger hashes it; the fake's own chain is intact by construction.
  const ledgerView = async (): Promise<LedgerView> => {
    const entries: LedgerRecord[] = [];
    let prev = CHAIN_BEFORE;
    for (const one of chain) {
      const hash = await sha256(JSON.stringify(sortedKeys({ ...one, prev })));
      entries.push({
        ...structuredClone(one),
        group: groupOf(one.type),
        prev,
        hash,
        sealed: one.seq <= SIGNED,
      });
      prev = hash;
    }
    const signed = chain.find((one) => one.type === 'checkpoint');
    return {
      entries,
      chain: { state: 'intact', to: lastEntry },
      checkpoint: signed ? { seq: SIGNED, at: signed.at } : undefined,
    };
  };
  // Pack Studio's drafts, by pack: their rules; the tests rerun and the changes are worked out
  // against the base each time a draft is read.
  const drafts = new Map<
    string,
    { base: { version: string; hash: string }; rules: StudioRule[] }
  >();
  // Versions signed by their author here, by pack, newest first.
  const signedVersions = new Map<
    string,
    { version: string; hash: string; signers: string[]; ledger: number }[]
  >();
  const holds = async (role: AccessRole) => (await myRoles()).includes(role);
  const isPackAuthor = () => holds('pack-author');
  // Whoever manages skills: an Admin or a Skill Approver.
  const managesSkills = async () =>
    (await myRoles()).some((role) => role === 'admin' || role === 'skill-approver');
  // Who signed each version as its author, by `pack@version`, so they can't also approve it.
  const versionAuthors = new Map<string, string>();
  const baseRules = (packId: string) => (packId === 'core' ? studioRules() : []);
  const draftOf = (packId: string): Draft | undefined => {
    const kept = drafts.get(packId);
    const pack = packs.find((one) => one.id === packId);
    if (!kept || !pack) return undefined;
    const tests = (packId === 'core' ? CORE_TESTS : []).map((one) => ({
      ...one,
      got: verdictOf(
        kept.rules.find((rule) => rule.id === one.rule),
        one.value,
      ),
    }));
    const before = baseRules(packId);
    const changes = kept.rules.flatMap((rule) =>
      (rule.bands ?? []).flatMap((band, index) => {
        const was = before.find((one) => one.id === rule.id)?.bands?.[index]?.upTo;
        return was === band.upTo
          ? []
          : [
              {
                rule: rule.id,
                what: `Band ${index + 1}'s limit`,
                before: `${was ?? 'none'} ${rule.unit ?? ''}`.trim(),
                after: `${band.upTo ?? 'none'} ${rule.unit ?? ''}`.trim(),
              },
            ];
      }),
    );
    return structuredClone({
      packId,
      title: pack.title,
      base: kept.base,
      rules: kept.rules,
      tests,
      changes,
    });
  };
  // A decided run's evidence pack, from its receipt and its entries in the chain (§7.16).
  const evidencePackOf = (runId: string): EvidencePack | undefined => {
    const events = runs.get(runId)?.events ?? [];
    const decision = events.find((one) => one.type === 'decision');
    const receipt = events.find((one) => one.type === 'receipt');
    if (decision?.type !== 'decision' || receipt?.type !== 'receipt') return undefined;
    const { deliverables = [], pack, routing = [], classification, model } = receipt.receipt;
    const seqs = chain.filter((one) => one.run === runId).map((one) => one.seq);
    const slice =
      seqs.length > 1
        ? `Entries ${seqs[0]} to ${seqs.at(-1)}`
        : seqs.length
          ? `Entry ${seqs[0]}`
          : 'No entries yet';
    return {
      runId,
      name: `${runId} evidence pack.zip`,
      holds: [
        { part: 'Deliverables', detail: deliverables.map((one) => one.name).join(', ') || 'None' },
        { part: 'Ledger slice', detail: slice },
        pack
          ? { part: 'Rule pack', detail: `${pack.name}@${pack.version}`, hash: pack.hash }
          : { part: 'Rule pack', detail: 'None' },
        {
          part: 'Models',
          detail: [...new Set(routing.map((one) => one.model))].join(', ') || model,
        },
        {
          part: 'Verification report',
          detail: 'How each hash and signature in the pack checks out',
        },
        { part: 'Verifier', detail: 'Checks the pack without 4CE running' },
      ],
      classification,
      // A stand-in size: the deliverables, and 64 KB for the rest.
      size: deliverables.reduce((sum, one) => sum + one.size, 0) + 65_536,
      policy:
        decision.outcome === 'released'
          ? { allowed: true }
          : {
              allowed: false,
              policy: 'Released work only',
              reason: 'This run was withheld, so nothing from it leaves 4CE.',
            },
    };
  };
  // Everyone with an account, the signed-in person first.
  const accounts = (): AdminUser[] => [
    ...(user ? [{ ...user, ...own, lastActive: new Date() }] : []),
    ...people,
  ];
  // Access roles and locks set on the users screen (WP-UI-15). Until set, a person's roles start
  // from their account's role, which sign-in reads and these never change.
  const access = new Map<string, { roles: AccessRole[]; locked: boolean }>();
  const STARTING: Record<User['role'], AccessRole[]> = {
    admin: ['admin'],
    user: ['author'],
    pending: [],
  };
  const accessOf = (one: AdminUser): UserAccess => {
    const held = access.get(one.id);
    return {
      id: one.id,
      name: one.name,
      email: one.email,
      roles: [...(held?.roles ?? STARTING[one.role])],
      groups: groups.filter((group) => group.members.includes(one.id)).map((group) => group.name),
      // The fake keeps no sign-ins, so a person's last activity stands in for their last sign-in.
      lastSignIn: one.lastActive,
      locked: held?.locked ?? false,
    };
  };
  const myRoles = async () => {
    if (known) return known();
    const self = user ? accounts()[0] : undefined;
    return self ? accessOf(self).roles : [];
  };
  // A change keeps at least one unlocked Admin, and writes a numbered config.change entry.
  const changeAccess = (id: string, change: { roles?: AccessRole[]; locked?: boolean }) => {
    const everyone = accounts().map(accessOf);
    const found = everyone.find((one) => one.id === id);
    if (!found) throw new Error('No such person.');
    const next = { ...found, ...change, roles: [...(change.roles ?? found.roles)] };
    const admins = everyone
      .map((one) => (one.id === id ? next : one))
      .filter((one) => one.roles.includes('admin') && !one.locked);
    if (admins.length === 0) {
      throw new Error(
        `${found.name} is the last unlocked Admin; make someone else an Admin first.`,
      );
    }
    access.set(id, { roles: [...next.roles], locked: next.locked });
    record('config.change', found.email);
    const ledger = write('config.change', {
      user: found.id,
      change: change.roles ? 'roles' : 'lock',
    });
    return { person: next, ledger };
  };
  const sameEmail = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();
  const person = (name: string, email: string, role: User['role']): AdminUser => ({
    id: `u-${email}`,
    name,
    email,
    role,
    created: new Date(),
    lastActive: new Date(),
  });
  const refuseTaken = (email: string) => {
    const taken = [user?.email ?? '', ...people.map((one) => one.email)];
    if (taken.some((one) => sameEmail(one, email))) {
      throw new Error(`An account with ${email} already exists.`);
    }
  };
  // Signing out returns the person's record to the others, and signing in takes one back out, so
  // a person is the same each time: their id, name and role, and the access roles kept by id.
  const leave = () => {
    if (user) people = [...people, { ...user, ...own, lastActive: new Date() }];
    user = undefined;
  };
  const enter = (one: AdminUser): User => {
    people = people.filter((other) => other.id !== one.id);
    own = { created: one.created, ...(one.avatar ? { avatar: one.avatar } : {}) };
    const { id, name, email, role, status } = one;
    user = { id, name, email, role, ...(status ? { status } : {}) };
    return user;
  };
  // Collections and their documents (WP-UI-09): the seeded ones and each made here, listed by name.
  // A document moves through ingest on this source's own clock whether anyone watches or not, and
  // each change wakes whoever watches.
  type KeptDocument = {
    collection: string;
    text: string;
    indexedAt?: Date;
    doc: CollectionDocument;
  };
  type KeptCollection = Pick<Collection, 'id' | 'name' | 'description' | 'owner'>;
  const collections: KeptCollection[] = structuredClone(COLLECTIONS);
  const kept: KeptDocument[] = COLLECTION_DOCUMENTS.map(
    ([collection, name, size, text], index) => ({
      collection,
      text,
      indexedAt: hoursAgo(60 * 24),
      doc: {
        id: `${collection}-${index + 1}`,
        name,
        kind: kindOf(name),
        size,
        hash: '',
        state: 'indexed',
        added: hoursAgo(60 * 24),
        addedBy: COLLECTIONS.find((one) => one.id === collection)?.owner.name ?? 'system',
      },
    }),
  );
  const hashed = Promise.all(kept.map(async (one) => (one.doc.hash = await sha256(one.text))));
  let made = 0;
  let knowledgeVersion = 0;
  const knowledgeWake: (() => void)[] = [];
  const knowledgeChanged = () => {
    knowledgeVersion += 1;
    for (const wake of knowledgeWake.splice(0)) wake();
  };
  // Settles at the first change after `seen`, or when the signal aborts.
  const knowledgeChange = (seen: number, signal?: AbortSignal) =>
    new Promise<void>((resolve) => {
      if (knowledgeVersion !== seen || signal?.aborted) return resolve();
      const done = () => {
        signal?.removeEventListener('abort', done);
        resolve();
      };
      knowledgeWake.push(done);
      signal?.addEventListener('abort', done, { once: true });
    });
  // A view now, then again after each change, until the signal aborts.
  async function* watching<T>(view: () => Promise<T>, signal?: AbortSignal) {
    while (!signal?.aborted) {
      const seen = knowledgeVersion;
      yield await view();
      await knowledgeChange(seen, signal);
    }
  }
  const owns = (one: KeptCollection) => one.owner.id === user?.id;
  // Every approved account, one with a role, may create a collection and then owns it.
  const mayCreate = async () => (await myRoles()).length > 0;
  const summary = (one: KeptCollection): Collection => {
    const mine = kept.filter((doc) => doc.collection === one.id);
    const indexed = mine.filter((doc) => doc.doc.state === 'indexed');
    const last = Math.max(...indexed.map((doc) => doc.indexedAt?.getTime() ?? 0));
    return {
      ...structuredClone(one),
      documents: indexed.length,
      ingesting: mine.filter((doc) => !['indexed', 'failed'].includes(doc.doc.state)).length,
      ...(indexed.length ? { lastIngest: new Date(last) } : {}),
    };
  };
  const collectionList = async (): Promise<CollectionList> => {
    await hashed;
    const may = await mayCreate();
    const byName = collections.toSorted((a, b) =>
      a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }),
    );
    return { collections: byName.map(summary), mayCreate: may };
  };
  // Installed skills (WP-SK-05), as installed or since approved, disabled or uninstalled here. What
  // one is and asks for is what its own files say; its name is its id, as in the open format.
  type KeptSkill = Omit<(typeof SKILL_SEED)[number], 'daysAgo'> &
    SkillManifest & {
      id: string;
      version: string;
      installed: Date;
      findings: SkillDetail['findings'];
    };
  const readFrom = (files: SkillFile[]) => {
    const manifest = validateSkill(files);
    return { ...manifest, id: manifest.name, version: manifest.version ?? '0.0.0' };
  };
  let installedSkills: KeptSkill[] = SKILL_SEED.map(({ daysAgo, ...one }) => ({
    ...structuredClone(one),
    ...readFrom(one.files),
    installed: new Date(Date.now() - daysAgo * 86_400_000),
    // Only a skill from outside is scanned: the others come signed, or from the organisation.
    findings: one.source === 'third-party' ? scanSkill(one.files, validateSkill(one.files)) : [],
  }));
  const skillOf = async (one: KeptSkill): Promise<InstalledSkill> => {
    const needed = one.packs.map((id) => {
      const pack = packs.find((each) => each.id === id);
      return { id, title: pack?.title ?? id, tier: pack?.tier ?? 1 };
    });
    const scripts = one.files.map((file) => file.path).filter((path) => kindOf(path) === 'py');
    // Tier-3 packs, scripts or network access need a second approver (§7.27).
    const risky = needed.some((pack) => pack.tier === 3) || scripts.length || one.network.length;
    return {
      id: one.id,
      name: one.name,
      description: one.description,
      source: one.source,
      version: one.version,
      hash: await sha256(one.files.map((file) => `${file.path}\n${file.text}`).join('\n')),
      status: one.status,
      ...(one.scope ? { scope: structuredClone(one.scope) } : {}),
      permissions: {
        documents: one.documents,
        tools: [...one.tools],
        packs: needed,
        scripts,
        network: [...one.network],
      },
      approversNeeded: risky ? 2 : 1,
      approvers: one.approvals.map((approval) => approval.name),
      installedBy: one.installedBy,
      installed: new Date(one.installed),
    };
  };
  const skillNamed = (id: string) => {
    const found = installedSkills.find((one) => one.id === id);
    if (!found) throw new Error('No such skill.');
    return found;
  };
  // An approval's scope with each group by name, refusing none and a group that doesn't exist.
  const scopeNames = (scope: SkillScope): SkillScope => {
    if (scope === 'organisation') return scope;
    if (!scope.length) throw new Error('Choose the organisation or at least one group.');
    return scope.map((id) => {
      const group = groups.find((one) => one.id === id);
      if (!group) throw new Error('No such group.');
      return group.name;
    });
  };
  const scopeKey = (scope?: SkillScope) =>
    scope === 'organisation' ? scope : [...(scope ?? [])].sort().join('\n');
  const collectionView = async (id: string): Promise<CollectionView | undefined> => {
    await hashed;
    const admin = await holds('admin');
    const one = collections.find((other) => other.id === id);
    return (
      one && {
        collection: summary(one),
        documents: kept
          .filter((doc) => doc.collection === id)
          .map((doc) => structuredClone(doc.doc)),
        limits: structuredClone(LIMITS),
        mayUpload: admin || owns(one),
      }
    );
  };
  // Moves a document through ingest at this source's pace, one change at a time: sent, scanned (the
  // EICAR test file is flagged), then read (a binary kind must start with its format's header, any
  // other must hold some text), then indexed.
  const ingest = async (one: KeptDocument) => {
    const step = async (ms: number, state: IngestState, reason?: string) => {
      await sleep(ms * pace);
      one.doc.state = state;
      if (reason) one.doc.reason = reason;
      if (state === 'indexed') one.indexedAt = new Date();
      knowledgeChanged();
    };
    await step(300, 'scanning');
    if (one.text.includes(SCAN_FLAG)) return step(800, 'failed', 'The malware scan flagged it.');
    await step(800, 'parsing');
    const header = HEADERS[one.doc.kind];
    const kind = one.doc.kind === 'pdf' ? 'a PDF' : `a ${one.doc.kind.toUpperCase()} file`;
    if (header && !one.text.startsWith(header))
      return step(1000, 'failed', `It couldn't be read as ${kind}.`);
    if (!header && !one.text.trim()) return step(1000, 'failed', 'No text could be read from it.');
    return step(1000, 'indexed');
  };

  return {
    async currentUser() {
      return user;
    },
    // As the demo's own person with that email, unless they're locked; one it doesn't know makes
    // a new person, named from the part before the @.
    async signIn(email) {
      leave();
      const known = people.find((one) => sameEmail(one.email, email));
      if (known && accessOf(known).locked) {
        throw new Error("This account is locked, so it can't sign in until it's unlocked.");
      }
      return enter(known ?? person(email.split('@')[0] || 'Asha Rao', email, 'admin'));
    },
    async signUp(name, email) {
      refuseTaken(email);
      leave();
      return enter(person(name, email, 'user'));
    },
    async signOut() {
      leave();
    },
    async setupStatus() {
      // The demo offers no sign-up link.
      return { firstAccount: !hasAccount, signUp: false };
    },
    async createFirstAccount(name, email) {
      hasAccount = true;
      leave();
      return enter(person(name, email, 'admin'));
    },
    // The capture account's workspace: no custom models, 7 tools.
    async workspaceCounts() {
      return {
        models: models.length,
        prompts: prompts.length,
        tools: toolList.length,
      };
    },
    async listModels() {
      return [...models];
    },
    async listBaseModels() {
      return BASE_MODELS;
    },
    async getUserSettings() {
      return structuredClone(settings);
    },
    async saveUserSettings(change) {
      const copy = structuredClone(change);
      const ui = copy.ui || settings.ui ? { ui: { ...settings.ui, ...copy.ui } } : {};
      settings = { ...settings, ...copy, ...ui };
    },
    async setStatus(status) {
      if (user) user = { ...user, status };
      if (user && !status) delete user.status;
    },
    async activeUsers() {
      return user ? 1 : 0;
    },
    async listMemories() {
      return memories
        .map((one) => ({ ...one }))
        .sort((a, b) => b.updated.getTime() - a.updated.getTime());
    },
    async addMemory(draft) {
      const memory = { ...draft, id: crypto.randomUUID(), updated: stamp() };
      memories.push(memory);
      return { ...memory };
    },
    async updateMemory(id, draft) {
      memories = memories.map((one) =>
        one.id === id ? { ...one, ...draft, updated: stamp() } : one,
      );
    },
    async deleteMemory(id) {
      memories = memories.filter((one) => one.id !== id);
    },
    async clearMemories() {
      memories = [];
    },
    async listPrompts() {
      return prompts.map((one) => ({ ...one }));
    },
    async getPrompt(id) {
      const found = prompt(id);
      return found && { ...found };
    },
    async createPrompt({ name, command, content, tags }) {
      const first: PromptVersion = {
        id: crypto.randomUUID(),
        content,
        message: 'Initial version',
        author: author(),
        created: new Date(),
      };
      const made: Prompt = {
        id: crypto.randomUUID(),
        name,
        command,
        content,
        tags,
        active: true,
        updated: new Date(),
        owner: user && { name: user.name, email: user.email },
        writable: true,
        liveVersion: first.id,
      };
      prompts.unshift(made);
      versions.set(made.id, [first]);
      return { ...made };
    },
    async updatePrompt(id, change) {
      Object.assign(prompt(id) ?? {}, change, { updated: new Date() });
    },
    async setPromptActive(id, active) {
      Object.assign(prompt(id) ?? {}, { active });
    },
    async deletePrompt(id) {
      const at = prompts.findIndex((one) => one.id === id);
      if (at >= 0) prompts.splice(at, 1);
      versions.delete(id);
    },
    async listVersions(id) {
      return [...(versions.get(id) ?? [])];
    },
    async addVersion(id, { content, message, live }) {
      const made: PromptVersion = {
        id: crypto.randomUUID(),
        content,
        message,
        author: author(),
        created: new Date(),
      };
      versions.get(id)?.unshift(made);
      if (live)
        Object.assign(prompt(id) ?? {}, { content, liveVersion: made.id, updated: new Date() });
    },
    async setLiveVersion(id, version) {
      const chosen = versions.get(id)?.find((one) => one.id === version);
      if (chosen)
        Object.assign(prompt(id) ?? {}, { content: chosen.content, liveVersion: chosen.id });
    },
    async deleteVersion(id, version) {
      if (prompt(id)?.liveVersion === version)
        throw new Error('Cannot delete the production version');
      const list = versions.get(id) ?? [];
      const at = list.findIndex((one) => one.id === version);
      if (at >= 0) list.splice(at, 1);
    },
    async listTools() {
      return toolList.map((one) => ({ ...one }));
    },
    async getTool(id) {
      const found = tool(id);
      return found && { ...found };
    },
    async createTool({ id, name, description, content }) {
      if (tool(id)) throw new Error(`A tool with the id "${id}" already exists.`);
      const made: Tool = {
        id,
        name,
        description,
        content,
        updated: new Date(),
        owner: user && { name: user.name, email: user.email },
        writable: true,
      };
      toolList.unshift(made);
      return { ...made };
    },
    async updateTool(id, change) {
      Object.assign(tool(id) ?? {}, change, { updated: new Date() });
    },
    async deleteTool(id) {
      const at = toolList.findIndex((one) => one.id === id);
      if (at >= 0) toolList.splice(at, 1);
    },
    async saveModel(record) {
      if ([...models, ...BASE_MODELS].some((model) => model.id === record.id)) {
        throw new Error(`The model id "${record.id}" is already in use. Choose another.`);
      }
      const saved = {
        id: record.id,
        name: record.name,
        base: record.base,
        updated: new Date(),
        owner: user && { name: user.name, email: user.email },
        enabled: true,
        hidden: false,
        writable: true,
      };
      models.unshift(saved);
      return saved;
    },
    async listChats(): Promise<ChatSummary[]> {
      return chats
        .filter((chat) => !archived.has(chat.id))
        .sort((a, b) => b.updated.getTime() - a.updated.getTime())
        .map(({ id, title, updated, outcome }) => ({ id, title, updated, outcome }));
    },
    async getChat(id) {
      const chat = chats.find((one) => one.id === id);
      return chat && { ...chat, messages: chat.messages.map(answered) };
    },
    async listUsers() {
      return accounts().map((one) => ({ ...one }));
    },
    async listStudio() {
      const approver = await holds('pack-approver');
      // Versions signed by their author alone wait for an approver.
      const waiting = approver
        ? [...signedVersions].flatMap(([packId, versions]) =>
            versions
              .filter((one) => one.signers.length === 1)
              .map((one) => ({
                packId,
                title: packs.find((pack) => pack.id === packId)?.title ?? packId,
                version: one.version,
                author: one.signers[0],
                ledger: one.ledger,
              })),
          )
        : [];
      if (!(await isPackAuthor())) return { packs: [], author: false, approver, waiting };
      return {
        author: true,
        approver,
        waiting,
        packs: packs.map(({ id, title, version }) => {
          const draft = draftOf(id);
          return {
            id,
            title,
            version,
            ...(draft
              ? {
                  draft: {
                    base: draft.base.version,
                    changes: draft.changes.length,
                    failing: draft.tests.filter((one) => one.got !== one.expect).length,
                  },
                }
              : {}),
          };
        }),
      };
    },
    async startDraft(packId) {
      if (!(await isPackAuthor())) throw new Error('Pack Studio needs the Pack Author role.');
      const pack = packs.find((one) => one.id === packId);
      if (!pack) throw new Error('That pack is not installed.');
      if (!drafts.has(packId))
        drafts.set(packId, {
          base: { version: pack.version, hash: PACK_HASHES[packId] ?? PACK.hash },
          rules: baseRules(packId),
        });
      const draft = draftOf(packId);
      if (!draft) throw new Error('That pack is not installed.');
      return draft;
    },
    async getDraft(packId) {
      return draftOf(packId);
    },
    // A draft becomes a version signed by its author only when it changed and every test passes.
    // The ledger has no documented type for the signature yet: `pack.sign` is the fake's proposal.
    async signDraft(packId, version) {
      if (!(await isPackAuthor())) throw new Error('Pack Studio needs the Pack Author role.');
      const draft = draftOf(packId);
      if (!draft) throw new Error('There is no draft of that pack.');
      if (!draft.changes.length) throw new Error('Nothing changed, so there is nothing to sign.');
      const failing = draft.tests.filter((one) => one.got !== one.expect).map((one) => one.id);
      if (failing.length) {
        const named =
          failing.length > 1
            ? `${failing.slice(0, -1).join(', ')} and ${failing.at(-1)} fail`
            : `${failing[0]} fails`;
        throw new Error(`${named}, so the draft can't be signed.`);
      }
      const chosen = version.trim();
      const parts = /^(\d+)\.(\d+)\.(\d+)$/.exec(chosen)?.slice(1).map(Number);
      if (!parts) throw new FieldError('version', 'A version is three numbers, like 1.1.0.');
      const base = draft.base.version.split('.').map(Number);
      const first = parts.findIndex((one, index) => one !== base[index]);
      if (first < 0 || parts[first] < base[first])
        throw new FieldError('version', `The new version must come after ${draft.base.version}.`);
      const hash = await sha256(
        JSON.stringify(sortedKeys({ packId, version: chosen, rules: draft.rules })),
      );
      const ledger = write(
        'pack.sign',
        { pack: packId, version: chosen, role: 'author' },
        { outputs: hash },
      );
      const signed = { version: chosen, hash, signers: [user?.name ?? 'system'], ledger };
      signedVersions.set(packId, [signed, ...(signedVersions.get(packId) ?? [])]);
      if (user) versionAuthors.set(`${packId}@${chosen}`, user.id);
      drafts.delete(packId);
      return { version: chosen, hash, ledger };
    },
    // The approver's signature makes a version installable (§7.1); its author can't give it.
    async approveVersion(packId, version) {
      if (!(await holds('pack-approver')))
        throw new Error('Approving a version needs the Pack Approver role.');
      const found = signedVersions.get(packId)?.find((one) => one.version === version);
      if (!found || found.signers.length > 1)
        throw new Error("That version isn't waiting for an approver.");
      if (versionAuthors.get(`${packId}@${version}`) === user?.id)
        throw new Error("Its author can't also approve it.");
      found.signers.push(user?.name ?? 'system');
      const ledger = write(
        'pack.sign',
        { pack: packId, version, role: 'approver' },
        { outputs: found.hash },
      );
      return { ledger };
    },
    // One band's limit; it has to sit between its neighbours', so the bands never overlap or
    // leave a gap.
    async setBandLimit(packId, ruleId, band, upTo) {
      const kept = drafts.get(packId);
      if (!kept) throw new Error('There is no draft of that pack.');
      const bands = kept.rules.find((one) => one.id === ruleId)?.bands;
      if (!bands) throw new Error("Only a band rule's limits change here.");
      if (band < 0 || band >= bands.length - 1)
        throw new Error('The last band has no limit: it covers the rest.');
      if (!Number.isFinite(upTo)) throw new FieldError('upTo', 'A limit must be a number.');
      const unit = kept.rules.find((one) => one.id === ruleId)?.unit;
      const shown = (limit: number) => [limit, unit].filter(Boolean).join(' ');
      const below = bands[band - 1]?.upTo;
      const above = bands[band + 1]?.upTo;
      if (below !== undefined && upTo <= below)
        throw new FieldError('upTo', `A limit must be above the band before's, ${shown(below)}.`);
      if (above !== undefined && upTo >= above)
        throw new FieldError('upTo', `A limit must be below the next band's, ${shown(above)}.`);
      bands[band] = { ...bands[band], upTo };
      const draft = draftOf(packId);
      if (!draft) throw new Error('There is no draft of that pack.');
      return draft;
    },
    async getEvidencePack(runId) {
      return evidencePackOf(runId);
    },
    // The zip is the backend's (§7.16); the fake gives its file card, hashing the manifest.
    async exportEvidencePack(runId) {
      const pack = evidencePackOf(runId);
      if (!pack) throw new Error('This run has not been decided yet.');
      if (!pack.policy.allowed) throw new Error(pack.policy.reason);
      const hash = await sha256(JSON.stringify(sortedKeys(pack)));
      const ledger = write('export', {}, { run: runId, outputs: hash });
      const { name, size, classification } = pack;
      return { file: { name, kind: 'zip', size, hash, classification, state: 'ready' }, ledger };
    },
    async listLedger() {
      return ledgerView();
    },
    // A release's fingerprint is on its receipt; its decision's entry is where it was recorded.
    async verifyRelease(fingerprint, at) {
      const view = await ledgerView();
      if (view.chain.state === 'unchecked') return { fingerprint, result: 'unchecked' };
      for (const [runId, run] of runs) {
        const receipt = run.events.find((one) => one.type === 'receipt');
        if (receipt?.type !== 'receipt' || receipt.receipt.fingerprint !== fingerprint) continue;
        const entry = view.entries.find(
          (one) =>
            one.type === 'approval.decision' &&
            one.run === runId &&
            one.refs.outcome === 'released',
        );
        if (!entry || (at !== undefined && entry.seq !== at)) continue;
        const subject = CASES.cases.find((one) => one.id === entry.case)?.identifier;
        return {
          fingerprint,
          result: 'released',
          entry: entry.seq,
          chain: view.chain,
          checkpoint: view.checkpoint,
          releasedAt: entry.at,
          ...(user ? { release: { runId, subject, approver: entry.actor } } : {}),
        };
      }
      return { fingerprint, result: 'unknown' };
    },
    // A run waiting at the gate is a pending approval for its gate role, asked for by its starter.
    async listApprovals() {
      const roles = await myRoles();
      const approvals = [...runs.values()]
        .filter((run) => !run.finished && !run.decided && run.events.at(-1)?.type === 'sign-off')
        .map((run): Approval => {
          const mine = run.by !== undefined && run.by.id === user?.id;
          const gateRole = run.gate?.role ?? 'reviewer';
          return {
            runId: run.id,
            question: run.question,
            pack: runPack(run.pack),
            gateRole,
            requestedBy: run.by?.name ?? '',
            since: new Date(run.events.at(-1)?.at ?? Date.now()).toISOString(),
            state: run.gate?.authority
              ? 'higher-role'
              : run.gate?.approvedBy?.length
                ? 'second-person'
                : 'pending',
            higherRole: run.gate?.authority?.role,
            // Not the person's to decide when they don't hold its role, started it under
            // maker-checker or already gave the first of two approvals.
            forMe:
              roles.includes(gateRole) &&
              !(run.gate?.makerChecker && mine) &&
              !run.gate?.approvedBy?.some((one) => one.id === user?.id),
            mine,
          };
        })
        .sort((a, b) => a.since.localeCompare(b.since));
      return { approvals, roles };
    },
    async listAccess() {
      return accounts().map(accessOf);
    },
    async myAccessRoles() {
      return myRoles();
    },
    async setAccessRoles(id, roles) {
      return changeAccess(id, { roles });
    },
    async setLocked(id, locked) {
      return changeAccess(id, { locked });
    },
    // The build's own list (vite.config.ts), not stand-in data: any source reads it the same way.
    async listNotices(using = fetch) {
      const response = await using('/third-party-notices.json').catch(() => undefined);
      if (!response?.ok) throw new Error(NOTICES_UNAVAILABLE);
      const list: unknown = await response.json().catch(() => undefined);
      if (!Array.isArray(list) || !list.length || !list.every(isNotice))
        throw new Error(NOTICES_MALFORMED);
      return list;
    },
    async addUser({ name, email, role }) {
      refuseTaken(email);
      const added: AdminUser = {
        id: crypto.randomUUID(),
        name: name.trim(),
        email: email.trim(),
        role,
        created: new Date(),
        lastActive: new Date(),
      };
      people = [...people, added];
      record('user.add', added.email);
      return { ...added };
    },
    async updateUser(id, { name, email, role, avatar }) {
      if (user?.id === id) user = { ...user, name, email, role };
      people = people.map((one) =>
        one.id === id ? { ...one, name, email, role, ...(avatar ? { avatar } : {}) } : one,
      );
      record('user.update', email);
    },
    async deleteUser(id) {
      const found = people.find((one) => one.id === id);
      if (!found) return;
      deleted.set(id, found);
      people = people.filter((one) => one.id !== id);
      record('user.delete', found.email);
    },
    async restoreUser(id) {
      const found = deleted.get(id);
      if (!found) return;
      deleted.delete(id);
      people = [...people, found];
      record('user.restore', found.email);
    },
    // Without groups or access rules yet, everyone reaches every model, base and tool.
    async previewAccess() {
      return {
        groups: [],
        models: BASE_MODELS.map((one) => one.name),
        knowledge: collections.map((one) => one.name),
        tools: toolList.map((one) => one.name),
      };
    },
    async listGroups() {
      return structuredClone(groups);
    },
    async createGroup(draft) {
      const group: Group = { ...structuredClone(draft), id: crypto.randomUUID(), members: [] };
      groups = [...groups, group];
      record('group.add', group.name);
      return structuredClone(group);
    },
    async updateGroup(id, draft) {
      groups = groups.map((one) => (one.id === id ? { ...one, ...structuredClone(draft) } : one));
      record('group.update', draft.name);
    },
    async deleteGroup(id) {
      const found = groups.find((one) => one.id === id);
      if (!found) return;
      deletedGroups.set(id, found);
      groups = groups.filter((one) => one.id !== id);
      record('group.delete', found.name);
    },
    async restoreGroup(id) {
      const found = deletedGroups.get(id);
      if (!found) return;
      deletedGroups.delete(id);
      groups = [...groups, found];
      record('group.restore', found.name);
    },
    async setGroupMember(groupId, userId, member) {
      const group = groups.find((one) => one.id === groupId);
      if (!group || group.members.includes(userId) === member) return;
      group.members = member
        ? [...group.members, userId]
        : group.members.filter((one) => one !== userId);
      record(member ? 'group.member.add' : 'group.member.remove', `${group.name}: ${userId}`);
    },
    async userGroups(userId) {
      return structuredClone(groups.filter((one) => one.members.includes(userId)));
    },
    async getDefaultPermissions() {
      return structuredClone(defaultPermissions);
    },
    async saveDefaultPermissions(permissions) {
      defaultPermissions = structuredClone(permissions);
      record('permissions.defaults', 'user role');
    },
    async leaderboard() {
      return standings(feedback);
    },
    async listFeedback() {
      return structuredClone(feedback).sort((a, b) => b.updated.getTime() - a.updated.getTime());
    },
    async deleteFeedback(id) {
      const found = feedback.find((one) => one.id === id);
      if (!found) return;
      deletedFeedback.set(id, found);
      feedback = feedback.filter((one) => one.id !== id);
      record('feedback.delete', `${found.modelId}: ${id}`);
    },
    async restoreFeedback(id) {
      const found = deletedFeedback.get(id);
      if (!found) return;
      deletedFeedback.delete(id);
      feedback = [...feedback, found];
      record('feedback.restore', `${found.modelId}: ${id}`);
    },
    async modelActivity(modelId, days) {
      const mine = feedback.filter(
        (one) => one.modelId === modelId || one.siblings.includes(modelId),
      );
      const first = mine.reduce((min, one) => Math.min(min, one.created.getTime()), Date.now());
      const count = days || Math.max(1, Math.ceil((Date.now() - first) / 86_400_000) + 1);
      return Array.from({ length: count }, (_, index) => {
        const day = new Date(Date.now() - (count - 1 - index) * 86_400_000)
          .toISOString()
          .slice(0, 10);
        const that = mine.filter((one) => one.created.toISOString().slice(0, 10) === day);
        const won = that.filter(
          (one) => (one.modelId === modelId) === (one.result === 1) && one.result !== 0,
        ).length;
        return { date: day, won, lost: that.filter((one) => one.result !== 0).length - won };
      });
    },
    async listFunctions() {
      return structuredClone(functions);
    },
    async getFunction(id) {
      const found = functions.find((one) => one.id === id);
      return found && structuredClone(found);
    },
    async getAdminSettings(panel) {
      return structuredClone(adminSettings.get(panel) ?? {});
    },
    async saveAdminSettings(panel, values) {
      adminSettings.set(panel, { ...adminSettings.get(panel), ...structuredClone(values) });
      record(`settings.${panel}`, Object.keys(values).join(', '));
    },
    async exportAdminData(kind) {
      if (kind === 'database') return undefined;
      record(`export.${kind}`, kind);
      if (kind === 'config') return JSON.stringify(Object.fromEntries(adminSettings));
      if (kind === 'chats') return JSON.stringify(chats);
      const everyone = [...(user ? [user] : []), ...people];
      const cell = (value: string) =>
        /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
      return [
        'id,name,email,role',
        ...everyone.map((one) => [one.id, one.name, one.email, one.role].map(cell).join(',')),
      ].join('\n');
    },
    async importAdminConfig(config) {
      const previous = structuredClone(Object.fromEntries(adminSettings));
      adminSettings.clear();
      for (const [panel, values] of Object.entries(structuredClone(config)))
        adminSettings.set(panel, values);
      record('config.import', Object.keys(config).join(', '));
      return previous;
    },
    // The fake keeps no uploads or vectors; it only records the request.
    async adminMaintenance(task) {
      record(`maintenance.${task}`, task);
    },
    // A small fixed week: three answers from the orchestrator to the administrator.
    async getAnalytics(days) {
      const span = (days || 7) + 1;
      const active: Record<number, number> = { 6: 1, 3: 2 };
      const today = Date.UTC(
        new Date().getUTCFullYear(),
        new Date().getUTCMonth(),
        new Date().getUTCDate(),
      );
      return {
        totals: { messages: 3, tokens: 4400, chats: 2, users: 1 },
        daily: Array.from({ length: span }, (_, index) => {
          const ago = span - 1 - index;
          return {
            date: new Date(today - ago * 86_400_000).toISOString().slice(0, 10),
            messages: active[ago] ?? 0,
          };
        }),
        models: [
          { id: '4ce-tony', name: '4CE / TONY (Orchestrator)', messages: 3, users: 1, chats: 2 },
        ],
        users: [{ id: 'u-admin', name: '4CE Administrator', messages: 3, tokens: 4400 }],
      };
    },
    async listNotes() {
      return structuredClone(notes).sort((a, b) => b.updated.getTime() - a.updated.getTime());
    },
    async getNote(id) {
      const found = notes.find((one) => one.id === id);
      return found && structuredClone(found);
    },
    async createNote({ title, content }) {
      const now = new Date();
      const note: Note = {
        id: crypto.randomUUID(),
        title,
        content,
        created: now,
        updated: now,
        owner: { name: user?.name ?? '', email: user?.email ?? '' },
      };
      notes = [...notes, note];
      return structuredClone(note);
    },
    async updateNote(id, { title, content }) {
      notes = notes.map((one) =>
        one.id === id ? { ...one, title, content, updated: new Date() } : one,
      );
    },
    async deleteNote(id) {
      const found = notes.find((one) => one.id === id);
      if (!found) return;
      deletedNotes.set(id, found);
      notes = notes.filter((one) => one.id !== id);
    },
    async restoreNote(id) {
      const found = deletedNotes.get(id);
      if (!found) return;
      deletedNotes.delete(id);
      notes = [...notes, found];
    },
    // A stand-in rewrite: the text tidied into sentences, sent a few words at a time.
    async *enhanceNote(content, signal) {
      const tidy = content
        .split(/\n+/)
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => line.charAt(0).toUpperCase() + line.slice(1).replace(/[.!?]?$/, '.'))
        .join('\n\n');
      for (const word of (tidy || 'Nothing to enhance yet.').split(/(?<= )/)) {
        if (signal?.aborted) return;
        if (pace) await new Promise((done) => setTimeout(done, 30 * pace));
        yield word;
      }
    },
    async listChannels() {
      return structuredClone(channels);
    },
    async getChannel(id) {
      const found = channels.find((one) => one.id === id);
      return found && structuredClone(found);
    },
    async createChannel({ name, description }) {
      const channel: Channel = {
        id: crypto.randomUUID(),
        name: name.trim().toLowerCase().replace(/\s+/g, '-'),
        description,
        members: user ? [user.id] : [],
      };
      channels = [...channels, channel];
      record('channel.add', channel.name);
      return structuredClone(channel);
    },
    async deleteChannel(id) {
      const found = channels.find((one) => one.id === id);
      if (!found) return;
      channels = channels.filter((one) => one.id !== id);
      channelMessages = channelMessages.filter((one) => one.channelId !== id);
      record('channel.delete', found.name);
    },
    async listChannelMessages(channelId) {
      return structuredClone(channelMessages.filter((one) => one.channelId === channelId));
    },
    async sendChannelMessage(channelId, { content, replyTo, threadId }) {
      const message: ChannelMessage = {
        id: crypto.randomUUID(),
        channelId,
        userId: user?.id ?? '',
        userName: user?.name ?? '',
        content,
        at: new Date(),
        pinned: false,
        edited: false,
        reactions: {},
        replyTo,
        threadId,
      };
      channelMessages = [...channelMessages, message];
      return structuredClone(message);
    },
    async editChannelMessage(id, content) {
      channelMessages = channelMessages.map((one) =>
        one.id === id ? { ...one, content, edited: true } : one,
      );
    },
    async deleteChannelMessage(id) {
      channelMessages = channelMessages.filter((one) => one.id !== id);
    },
    async pinChannelMessage(id, pinned) {
      channelMessages = channelMessages.map((one) => (one.id === id ? { ...one, pinned } : one));
    },
    async reactChannelMessage(id, emoji) {
      const me = user?.id ?? '';
      channelMessages = channelMessages.map((one) => {
        if (one.id !== id) return one;
        const who = one.reactions[emoji] ?? [];
        const next = who.includes(me) ? who.filter((name) => name !== me) : [...who, me];
        const reactions = { ...one.reactions, [emoji]: next };
        if (!next.length) delete reactions[emoji];
        return { ...one, reactions };
      });
    },
    // Presence is simulated: the other member types now and then.
    async channelTyping() {
      return Math.floor(Date.now() / 7000) % 3 === 0 ? ['4CE Administrator'] : [];
    },
    // Stand-in model output for the playground, sent a few words at a time.
    async *playgroundStream(input, signal) {
      const last = input.kind === 'chat' ? (input.messages.at(-1)?.content ?? '') : input.prompt;
      const text =
        input.kind === 'chat'
          ? `This is a sample reply from ${input.model || 'the model'} to: "${last.slice(0, 80)}".`
          : ' and the text carries on from where the prompt stopped, one phrase at a time.';
      for (const word of text.split(/(?<= )/)) {
        if (signal?.aborted) return;
        if (pace) await new Promise((done) => setTimeout(done, 30 * pace));
        yield word;
      }
    },
    async listCalendars() {
      return structuredClone(calendars);
    },
    async createCalendar({ name, color }) {
      const calendar = { id: crypto.randomUUID(), name, color };
      calendars = [...calendars, calendar];
      return { ...calendar };
    },
    async listEvents() {
      return structuredClone(events);
    },
    async saveEvent(event) {
      const saved: CalendarEvent = {
        ...structuredClone(event),
        id: event.id ?? crypto.randomUUID(),
      };
      events = [...events.filter((one) => one.id !== saved.id), saved];
      return structuredClone(saved);
    },
    async deleteEvent(id) {
      const found = events.find((one) => one.id === id);
      if (!found) return;
      deletedEvents.set(id, found);
      events = events.filter((one) => one.id !== id);
    },
    async restoreEvent(id) {
      const found = deletedEvents.get(id);
      if (!found) return;
      deletedEvents.delete(id);
      events = [...events, found];
    },
    async listAutomations() {
      return structuredClone(automations);
    },
    async getAutomation(id) {
      const found = automations.find((one) => one.id === id);
      return found && structuredClone(found);
    },
    async saveAutomation(draft) {
      const before = automations.find((one) => one.id === draft.id);
      const saved: Automation = {
        ...structuredClone(draft),
        id: draft.id ?? crypto.randomUUID(),
        runs: before?.runs ?? [],
      };
      automations = before
        ? automations.map((one) => (one.id === saved.id ? saved : one))
        : [...automations, saved];
      return structuredClone(saved);
    },
    async deleteAutomation(id) {
      const found = automations.find((one) => one.id === id);
      if (!found) return;
      deletedAutomations.set(id, found);
      automations = automations.filter((one) => one.id !== id);
    },
    async restoreAutomation(id) {
      const found = deletedAutomations.get(id);
      if (!found) return;
      deletedAutomations.delete(id);
      automations = [...automations, found];
    },
    async runAutomation(id) {
      automations = automations.map((one) =>
        one.id === id
          ? { ...one, runs: [{ at: new Date(), chatId: CHATS[0]?.id }, ...one.runs] }
          : one,
      );
    },
    // Only the signed-in person has chats in the fake.
    async userChats(id) {
      return id === user?.id ? this.listChats() : [];
    },
    async adminLedger() {
      return ledger.map((entry) => ({ ...entry }));
    },
    async getProfile() {
      return structuredClone({ ...profile, name: user?.name ?? '' });
    },
    async saveProfile({ name, ...rest }) {
      profile = structuredClone(rest);
      if (user) user = { ...user, name };
    },
    // The fake cannot check the current password; it only refuses a missing one. Neither
    // password is kept.
    async changePassword(current, next) {
      if (!current || !next) throw new Error('Enter your current and new password.');
    },
    async getUsage() {
      return usage();
    },
    async exportChats() {
      return structuredClone(chats);
    },
    async importChats(list) {
      const added = list.map((one) => ({
        id: crypto.randomUUID(),
        title: one.title,
        messages: structuredClone(one.messages),
        updated: new Date(),
      }));
      chats = [...added, ...chats];
      return added.length;
    },
    async archiveAllChats() {
      for (const chat of chats) archived.add(chat.id);
    },
    async listArchivedChats() {
      return chats
        .filter((chat) => archived.has(chat.id))
        .sort((a, b) => b.updated.getTime() - a.updated.getTime())
        .map(({ id, title, updated, outcome }) => ({ id, title, updated, outcome }));
    },
    async unarchiveChat(id) {
      archived.delete(id);
    },
    async unarchiveAllChats() {
      archived.clear();
    },
    async deleteChat(id) {
      chats = chats.filter((chat) => chat.id !== id);
      archived.delete(id);
    },
    async deleteAllChats() {
      chats = [];
      archived.clear();
    },
    async ask(chatId, question) {
      const run = keep({ id: crypto.randomUUID(), chatId, question, events: [], finished: false });
      if (user) run.by = { id: user.id, name: user.name };
      // Standing in for the policy engine (§7.4): §4.5 makes maker-checker always-on at tier 3;
      // the fake turns it on from tier 2, so the demo's second sector pack needs a second person.
      // As for its other demo runs, the question picks the rest: one asking for two people plays
      // under the two-person rule; one about the batch size carries the stored run's authority
      // result (R7), routing the approval to a higher role.
      const authority = /batch size/i.test(question) ? ASSESSMENTS[0]?.authority : undefined;
      if (run.by)
        run.gate = {
          // The higher role is one of the pack's own roles, whose core role decides: the stand-in
          // packs give their Approver to Admins (demo data; how a rule pack names it is open, R1).
          role: authority ? 'admin' : 'reviewer',
          startedBy: run.by,
          makerChecker: workingPack().tier >= 2,
          // Its pack's names for the roles name who approves, whichever pack is working later.
          pack: runPack(run.pack),
          ...(/two people/i.test(question) ? { approvedBy: [] } : {}),
          ...(authority ? { authority } : {}),
        };
      const gate = run.gate;
      const gated = (steps: Step[]) =>
        steps.map((step) =>
          gate && step.event.type === 'sign-off'
            ? { ...step, event: { ...step.event, request: { ...step.event.request, gate } } }
            : step,
        );
      runs.set(run.id, run);
      // The question and its answer stay with the chat; getChat fills the answer in from the run.
      const at = new Date();
      const asked: Message[] = [
        { id: `m-${run.id}-q`, role: 'user', text: question, at },
        { id: `m-${run.id}-a`, role: 'response', text: '', at, runId: run.id },
      ];
      chats = chats.map((chat) =>
        chat.id === chatId ? { ...chat, messages: [...chat.messages, ...asked] } : chat,
      );
      // A question about the connection dropping loses it once, so resuming can be seen.
      if (/drop/i.test(question)) run.drop = DROP_AFTER;
      // A question about the server being down plays a run that stops at the Analyst, so the
      // run error card can be seen without a backend.
      if (/server down/i.test(question)) void play(run, failing());
      // A question about rounding plays a run the Challenger sends back once.
      else if (/rounded/i.test(question)) void play(run, gated(replanned()));
      else void play(run, gated(script()));
      return run.id;
    },
    async listPacks() {
      return structuredClone(packs);
    },
    async getPack(id) {
      const found = packs.find((one) => one.id === id);
      if (!found) return undefined;
      // Core's detail is what the stored run used: its rules, its calculations and its hash.
      const core = found.id === 'core';
      const assessment = ASSESSMENTS[0];
      const signers = [found.signatures.author, found.signatures.approver].filter(
        (one): one is string => Boolean(one),
      );
      return structuredClone({
        ...found,
        locales: ['en', 'hi'],
        profile: core ? 'Small' : 'Medium',
        hash: PACK_HASHES[found.id] ?? PACK.hash,
        rules: core
          ? (assessment?.verdicts ?? []).map((one) => ({
              id: one.rule,
              parameter: one.parameter,
              limits: one.limits ?? '',
              clause: one.clause,
              effective: '2026-10-01',
              lastFired: hoursAgo(1.99).toISOString(),
            }))
          : [],
        calculators: core
          ? (assessment?.calculations ?? []).map((one) => ({
              name: one.name,
              inputs: one.inputs.map((input) => input.name),
              output: one.output.unit ?? '',
            }))
          : [],
        versions: [
          // Versions signed in Pack Studio here, newest first, then the ones the pack came with.
          ...(signedVersions.get(found.id) ?? []),
          ...(core
            ? [
                { version: '1.0.0', hash: PACK.hash, signers, ledger: 1001 },
                { version: '0.9.0', hash: PACK_HASHES.previous ?? PACK.hash, signers, ledger: 980 },
              ]
            : [
                {
                  version: found.version,
                  hash: PACK_HASHES[found.id] ?? PACK.hash,
                  signers,
                  ledger: 1010,
                },
              ]),
        ],
      });
    },
    async setPackActive(id, active) {
      const found = packs.find((one) => one.id === id);
      if (!found) throw new Error('That pack is not installed.');
      if (active) {
        if (!found.signatures.approver)
          throw new Error(`${found.title} has no approver's signature, so it can't be trusted.`);
        if (found.tests.failed.length)
          throw new Error(`${found.title} fails its test ${found.tests.failed.join(', ')}.`);
        const missing = found.dependencies.filter(
          (needed) => !packs.some((one) => one.id === needed && one.active),
        );
        if (missing.length)
          throw new Error(`${found.title} needs ${missing.join(', ')} active first.`);
      }
      found.active = active;
      const ledger = write(active ? 'pack.activate' : 'pack.deactivate', {
        pack: found.id,
        version: found.version,
      });
      return { pack: structuredClone(found), ledger };
    },
    async getWorkingPack() {
      const found = workingPack();
      if (!found) throw new Error('No pack is installed.');
      return structuredClone(found);
    },
    async setWorkingPack(id) {
      const found = packs.find((one) => one.id === id);
      if (!found) throw new Error('That pack is not installed.');
      if (!found.active) throw new Error(`${found.title} is not active.`);
      workingId = id;
      return structuredClone(found);
    },
    listCollections: collectionList,
    watchCollections(signal) {
      return watching(collectionList, signal);
    },
    async createCollection({ name, description }) {
      if (!(await mayCreate()))
        throw new Error('Only an approved account can create a collection.');
      if (!name.trim()) throw new FieldError('name', 'A collection needs a name.');
      made += 1;
      const one: KeptCollection = {
        id: `collection-${made}`,
        name: name.trim(),
        description: description.trim(),
        owner: { id: user?.id ?? '', name: user?.name ?? '' },
      };
      collections.push(one);
      knowledgeChanged();
      return summary(one);
    },
    async *watchCollection(id, signal) {
      for await (const view of watching(() => collectionView(id), signal)) {
        yield view;
        if (!view) return;
      }
    },
    async uploadDocument(id, file) {
      await hashed;
      const one = collections.find((other) => other.id === id);
      if (!one) throw new Error("That collection doesn't exist.");
      if (!(await holds('admin')) && !owns(one))
        throw new Error("Only the collection's owner or an Admin can add documents to it.");
      const kind = kindOf(file.name);
      const kinds = LIMITS.kinds.map((other) => other.toUpperCase());
      if (!LIMITS.kinds.includes(kind))
        throw new Error(
          `A collection takes ${kinds.slice(0, -1).join(', ')} and ${kinds.at(-1)} files.`,
        );
      if (file.size > LIMITS.maxBytes)
        throw new Error(`Files can be up to ${LIMITS.maxBytes / 1024 / 1024} MB.`);
      const bytes = await file.arrayBuffer();
      const hash = await sha256(bytes);
      const same = kept.find(
        (doc) => doc.collection === id && doc.doc.hash === hash && doc.doc.state !== 'failed',
      );
      if (same) return { document: structuredClone(same.doc), duplicate: true };
      made += 1;
      const added: KeptDocument = {
        collection: id,
        text: new TextDecoder().decode(bytes),
        doc: {
          id: `document-${made}`,
          name: file.name,
          kind,
          size: file.size,
          hash,
          state: 'uploading',
          added: new Date(),
          addedBy: user?.name ?? 'system',
        },
      };
      kept.unshift(added);
      // The file store writes one entry per stored file, its content's hash as the output and
      // never its name (docs/architecture/storage.md).
      write(
        'file.write',
        {
          file: added.doc.id,
          size: String(file.size),
          content_type: file.type || 'application/octet-stream',
        },
        { outputs: hash },
      );
      knowledgeChanged();
      void ingest(added);
      return { document: structuredClone(added.doc), duplicate: false };
    },
    // Built-in skills first, then the rest newest first.
    // Whoever manages skills sees every one; anyone else, the approved ones that reach them.
    async listInstalledSkills() {
      const manages = await managesSkills();
      const mine = groups.filter((one) => one.members.includes(user?.id ?? ''));
      const reaches = ({ status, scope }: KeptSkill) =>
        status === 'approved' &&
        (scope === 'organisation' || mine.some((group) => scope?.includes(group.name)));
      const builtIn = (one: KeptSkill) => Number(one.source === 'built-in');
      const shown = installedSkills
        .filter((one) => manages || reaches(one))
        .sort(
          (a, b) =>
            builtIn(b) - builtIn(a) ||
            (builtIn(a) ? 0 : b.installed.getTime() - a.installed.getTime()),
        );
      return Promise.all(shown.map(skillOf));
    },
    async getInstalledSkill(id) {
      const one = installedSkills.find((each) => each.id === id);
      if (!one) return undefined;
      const skill = await skillOf(one);
      return {
        skill,
        instructions: one.files.find((file) => file.path === 'SKILL.md')?.text ?? '',
        files: one.files.map(({ path, text }) => ({
          path,
          size: new TextEncoder().encode(text).length,
          text,
        })),
        findings: structuredClone(one.findings),
        tests: structuredClone(one.tests),
        versions: [{ version: one.version, hash: skill.hash, installed: new Date(one.installed) }],
        ledger: chain
          .filter((entry) => entry.type.startsWith('skill.') && entry.refs.skill === id)
          .map(({ seq, type, at, actor }) => ({ seq, type, at, actor })),
        mayApprove: await holds('skill-approver'),
      };
    },
    // Each step takes a moment at this source's pace, and what it finds wrong ends the install there.
    async *installSkill(chosen, signal) {
      if (!(await managesSkills()))
        throw new Error('Installing a skill needs the Admin or Skill Approver role.');
      const working = () => sleep(700 * pace, signal);
      await working();
      const files = await readSkill(chosen);
      const read = readFrom(files);
      if (installedSkills.some((one) => one.id === read.id))
        throw new Error(`${read.name} is already installed.`);
      yield { step: 'validate', name: read.name, version: read.version, files: files.length };
      await working();
      const findings = scanSkill(files, validateSkill(files));
      yield { step: 'scan', findings: structuredClone(findings) };
      await working();
      const missing = read.packs.find((id) => !packs.some((pack) => pack.id === id));
      if (missing)
        throw new Error(`${read.name} needs the pack ${missing}, which isn't installed.`);
      const made: KeptSkill = {
        ...read,
        source: 'third-party',
        status: 'draft',
        approvals: [],
        installedBy: user?.name ?? 'system',
        installed: new Date(),
        files,
        findings,
        // They have yet to run, which only the server can do.
        tests: files
          .filter((file) => file.path.startsWith('tests/'))
          .map((file) => ({ name: file.path })),
      };
      yield { step: 'permissions', permissions: (await skillOf(made)).permissions };
      await working();
      checkDependencies(files);
      yield { step: 'dependencies' };
      await working();
      if (signal?.aborted) return;
      installedSkills.push(made);
      const skill = await skillOf(made);
      const ledger = write(
        'skill.install',
        { skill: made.id, version: made.version },
        { outputs: skill.hash },
      );
      yield { step: 'draft', skill, ledger };
    },
    // A second approval covers what the first did; a disabled skill starts its approvals again.
    async approveSkill(id, scope) {
      if (!(await holds('skill-approver')))
        throw new Error('Approving a skill needs the Skill Approver role.');
      const one = skillNamed(id);
      if (one.status === 'approved')
        throw new Error('Only a draft or a disabled skill waits for approval.');
      const named = scopeNames(scope);
      const before = one.status === 'disabled' ? [] : one.approvals;
      if (before.some((approval) => approval.id === user?.id))
        throw new Error('A second approver must be someone else.');
      if (before.length && scopeKey(one.scope) !== scopeKey(named))
        throw new Error('A second approval must cover what the first did.');
      const { approversNeeded, hash } = await skillOf(one);
      one.approvals = [...before, { id: user?.id ?? '', name: user?.name ?? 'system' }];
      one.status = one.approvals.length >= approversNeeded ? 'approved' : 'draft';
      one.scope = named;
      const ledger = write(
        'skill.approve',
        {
          skill: id,
          version: one.version,
          for: scope === 'organisation' ? scope : scope.join(','),
        },
        { outputs: hash },
      );
      return { skill: await skillOf(one), ledger };
    },
    async disableSkill(id) {
      const one = skillNamed(id);
      if (one.status !== 'approved') throw new Error('Only an approved skill can be disabled.');
      one.status = 'disabled';
      const ledger = write('skill.disable', { skill: id, version: one.version });
      return { skill: await skillOf(one), ledger };
    },
    // Built-in skills come with 4CE and a pack's skills with their pack, so those stay.
    async uninstallSkill(id) {
      const one = skillNamed(id);
      if (one.source === 'built-in')
        throw new Error("A built-in skill can't be uninstalled; disable it instead.");
      if (one.source === 'pack')
        throw new Error("A pack's skill goes with its pack; disable it instead.");
      installedSkills = installedSkills.filter((each) => each !== one);
      const ledger = write('skill.uninstall', { skill: id, version: one.version });
      return { ledger };
    },
    async getSovereignty() {
      // Nothing leaves: the monitor sampled just now, the canary was blocked half an hour ago.
      return {
        external: 0,
        sampledAt: new Date().toISOString(),
        canary: { result: 'blocked', at: hoursAgo(0.5).toISOString() },
        audit: [
          { surface: "4CE's configuration", verdict: 'PASS' },
          { surface: 'Connectors', verdict: 'PASS' },
          { surface: 'Installed packs', verdict: 'PASS' },
          { surface: "Bundled services' silence settings", verdict: 'PASS' },
        ],
        auditedAt: hoursAgo(1).toISOString(),
        defaultDeny: true,
        connectors: [],
      };
    },
    async listCases() {
      // The pack names its subject: the list takes the working pack's word.
      return structuredClone({
        ...CASES,
        subject: workingPack()?.vocabulary.subject ?? CASES.subject,
      });
    },
    async getCase(id) {
      const summary = CASES.cases.find((one) => one.id === id);
      const detail = CASE_DETAIL[id];
      if (!summary || !detail) return undefined;
      const { identifier, type, pack } = summary;
      return structuredClone({ id, identifier, type, pack, ...detail });
    },
    // The stored run's assessment, or any run's once its Analyst is done. Every run reads what the
    // stored run read, so it has the same verdicts, under the pack it was asked under; it carries
    // the authority result only when an authority rule routed its gate.
    async getAssessment(runId) {
      const found = ASSESSMENTS.find((one) => one.runId === runId);
      if (found) return structuredClone(found);
      const run = runs.get(runId);
      const stored = ASSESSMENTS[0];
      const analysed = run?.events.some((one) => one.type === 'status' && one.stage === 'author');
      if (!run || !stored || !analysed) return undefined;
      return structuredClone({
        runId,
        pack: sealedPack(run.pack),
        verdicts: stored.verdicts,
        ...(stored.calculations ? { calculations: stored.calculations } : {}),
        ...(run.gate?.authority ? { authority: run.gate.authority } : {}),
      });
    },
    async getEvidence(id) {
      const found = evidence.find((one) => one.id === id);
      return found && structuredClone(found);
    },
    async verifyObservation(evidenceId, observationId) {
      const found = observation(evidenceId, observationId);
      found.verified ??= { by: user?.name ?? 'Asha Rao', at: new Date().toISOString() };
      return structuredClone(found);
    },
    async correctObservation(evidenceId, observationId, value, unit) {
      const found = observation(evidenceId, observationId);
      if (found.verified) throw new Error('This observation is already verified.');
      const entered = value.trim();
      if (!entered) throw new FieldError('value', 'Enter the right value.');
      // A value with units is a number, in one of its dimension's units.
      if (found.units && !/^-?\d+(\.\d+)?$/.test(entered))
        throw new FieldError('value', 'Enter a number.');
      if (found.units ? !unit || !found.units.includes(unit) : unit)
        throw new FieldError(
          'unit',
          found.units ? `Use one of ${found.units.join(', ')}.` : 'This value takes no unit.',
        );
      found.read = { value: found.value, unit: found.unit };
      found.value = entered;
      found.unit = unit;
      found.verified = { by: user?.name ?? 'Asha Rao', at: new Date().toISOString() };
      return structuredClone(found);
    },
    async getRun(id) {
      const run = runs.get(id);
      if (!run) return undefined;
      const { chatId, question, events, finished } = run;
      return { id, chatId, question, events: [...events], finished };
    },
    async *followRun(id, after, signal) {
      const run = runs.get(id);
      if (!run) throw new Error('No such run.');
      let next = Math.max(0, after);
      while (!signal?.aborted) {
        const event = run.events[next];
        if (event) {
          next += 1;
          yield event;
          if (run.drop === event.seq) {
            run.drop = undefined;
            return;
          }
        } else if (run.finished) return;
        else await changed(run, signal);
      }
    },
    async cancelRun(id) {
      const run = runs.get(id);
      if (!run || run.finished) return;
      run.stop.abort();
      append(run, { type: 'stopped' });
    },
    async decide(runId, outcome, reason) {
      // Asked first, so nothing can happen to the run between its checks and the decision.
      const roles = await myRoles();
      const run = runs.get(runId);
      if (!run || run.finished || run.decided || run.events.at(-1)?.type !== 'sign-off')
        throw new Error('This run is not waiting for sign-off.');
      if (reason !== undefined && !reason.trim()) throw new Error('A return needs a reason.');
      const gate = run.gate;
      if (outcome === 'released' && gate) {
        if (gate.authority && !roles.includes(gate.role))
          throw new Error(`This needs a higher role: ${gate.authority.role}.`);
        if (gate.makerChecker && gate.startedBy.id === user?.id)
          throw new Error('You started this run, so someone else must approve it.');
        if (gate.approvedBy && user) {
          if (gate.approvedBy.some((one) => one.id === user?.id))
            throw new Error('You approved this once; a second person must approve it.');
          if (gate.approvedBy.length === 0) {
            // The first of two approvals: the run stays at the gate and says who approved.
            run.gate = { ...gate, approvedBy: [{ id: user.id, name: user.name }] };
            const last = run.events.at(-1);
            if (last?.type === 'sign-off')
              append(run, { type: 'sign-off', request: { ...last.request, gate: run.gate } });
            return;
          }
        }
      }
      run.decided = true;
      const why = outcome === 'withheld' ? reason?.trim() : undefined;
      const seconds = working(run.events);
      const pack = sealedPack(run.pack);
      void play(run, closing(outcome, user?.name ?? 'Asha Rao', { seconds, reason: why, pack }));
    },
  };
}

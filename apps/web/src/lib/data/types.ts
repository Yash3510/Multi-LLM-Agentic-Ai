// The web app's data contract (docs/architecture/web-data-contract.md). Screens read only these
// types; a source (the fake replay today, the 4CE API later) produces them.

/** The six run roles. The stage rail draws all but Reader, as the running app does. */
export type Role = 'planner' | 'reader' | 'analyst' | 'author' | 'challenger' | 'sign-off';

/** How a chat's last run ended: its sidebar marker. */
export type Outcome = 'released' | 'withheld' | 'interrupted' | 'done' | 'direct';

export interface ChatSummary {
  id: string;
  title: string;
  updated: Date;
  outcome?: Outcome;
}

export interface Source {
  /** The citation number shown as [n]. */
  index: number;
  title: string;
  /** The cited passage. */
  passage: string;
  /** The evidence the passage was read from, when it came from one. */
  evidenceId?: string;
}

/** One thing the Reader read off a page: where it is, what it says, and how sure it was. */
export interface Observation {
  id: string;
  /** Its number, in reading order. */
  index: number;
  /** The page it is on, from 1. */
  page: number;
  /** Its box, as fractions of the page's width and height. */
  box: { x: number; y: number; width: number; height: number };
  /** The pack's label for what was read. */
  label: string;
  value: string;
  unit?: string;
  /** The units of its parameter's dimension, which a correction must use; none without a unit. */
  units?: string[];
  /** How sure the Reader was, from 0 to 1; below 1 the screen asks for a check. */
  confidence: number;
  /** Who verified it, as read or corrected, and when (an ISO time); absent until someone does. */
  verified?: { by: string; at: string };
  /** What the Reader read, kept once someone corrects it; `value` and `unit` are the correction. */
  read?: { value: string; unit?: string };
}

/** One rule's verdict on a run: the Rule Engine's, never the model's (§4.6). */
export interface RuleVerdict {
  /** The rule's id in its pack. */
  rule: string;
  /** band, enum, presence, expression, date or authority. */
  type: string;
  /** The pack's label for the parameter it judged. */
  parameter: string;
  /** The value it used and its unit; absent when nothing was read (NO DATA). */
  value?: string;
  unit?: string;
  /** The observation the value came from, to open its evidence box. */
  observation?: { evidenceId: string; index: number };
  /** The limits that decided it, as written. */
  limits?: string;
  verdict: 'PASS' | 'REVIEW' | 'FAIL' | 'NO DATA';
  clause: string;
  disposition?: string;
  /** The rule as written, a line per band or its expression, for expanding its row. */
  definition: string[];
}

/** A calculation the rules ran: its inputs, each step as written, and its output, with units. */
export interface Calculation {
  name: string;
  inputs: { name: string; value: string; unit?: string }[];
  /** Each step as written, in order. */
  steps: string[];
  output: { value: string; unit?: string };
  /** The name of the workbook deliverable it is in. */
  workbook?: string;
}

/** The authority rule's result: the value judged, the matrix row that matched, who must decide. */
export interface AuthorityResult {
  rule: string;
  parameter: string;
  value: string;
  unit?: string;
  /** The matrix row that matched, as written. */
  row: string;
  clause: string;
  /** The `<Gate role>` the result requires. */
  role: string;
}

/** How the rules decided a run: the pack, each rule's verdict, the calculations and authority. */
export interface Assessment {
  runId: string;
  pack: { name: string; version: string; hash: string };
  verdicts: RuleVerdict[];
  calculations?: Calculation[];
  authority?: AuthorityResult;
}

/** A case in the list: its subject's identifier and type, the pack, and where it stands. */
export interface CaseSummary {
  id: string;
  /** The subject's identifier, as the pack names it. */
  identifier: string;
  /** The subject's type, from the pack. */
  type: string;
  pack: { name: string; version: string };
  /** The latest verdict over its evidence, once rules have run. */
  verdict?: RuleVerdict['verdict'];
  /** A run on it is waiting for sign-off. */
  awaiting: boolean;
  /** Its last activity (an ISO time). */
  activity: string;
}

/** The cases, newest activity first, and the pack's word for their subject. */
export interface CaseList {
  subject: { one: string; many: string };
  cases: CaseSummary[];
}

/** Something that happened on a case, for its timeline. */
export interface CaseEvent {
  /** When (an ISO time). */
  at: string;
  kind: 'evidence' | 'run' | 'verdict' | 'approval';
  /** What happened, in a line. */
  text: string;
  /** The run or evidence it points at, to open it. */
  runId?: string;
  evidenceId?: string;
}

/** An observation on a case: where it was read, what it says, and how a rule judged it. */
export interface CaseObservation {
  evidenceId: string;
  /** Its box: the observation's number in its evidence. */
  index: number;
  parameter: string;
  value: string;
  unit?: string;
  /** The rule that judged it and its verdict, once rules have run on it. */
  rule?: string;
  verdict?: RuleVerdict['verdict'];
}

/** A case: its subject and attributes, what happened on it, its evidence and its runs. */
export interface Case {
  id: string;
  identifier: string;
  type: string;
  pack: { name: string; version: string };
  /** The subject's attributes, as the pack names them. */
  attributes: { label: string; value: string }[];
  /** Newest first. */
  timeline: CaseEvent[];
  /** Each piece: its name, the `<Document kind>` it was read as, its pages, observations read. */
  evidence: { id: string; name: string; kind: string; pages: number; observations: number }[];
  runs: { id: string; question: string; outcome?: 'released' | 'withheld'; at: string }[];
  /** What was read across its evidence, with the rule and verdict on each. */
  observations: CaseObservation[];
  /** Its deliverables, as file cards. */
  deliverables: FileInfo[];
}

/** What the egress monitor, the canary and the surface audit say about anything leaving. */
export interface Sovereignty {
  /** External connections counted; absent when the egress monitor isn't running. */
  external?: number;
  /** When the monitor last sampled (an ISO time). */
  sampledAt?: string;
  /** The canary's last run: blocked, or it reached the outside. */
  canary: { result: 'blocked' | 'reached'; at: string };
  /** Each surface audited, with its verdict and, when it fails, why. */
  audit: { surface: string; verdict: 'PASS' | 'FAIL'; detail?: string }[];
  auditedAt: string;
  /** Outbound traffic is denied unless a rule allows it. */
  defaultDeny: boolean;
  /** Connectors and the web broker switched on, with where each may reach. */
  connectors: { name: string; destinations: string[] }[];
}

/** An installed pack: what it is, whether it can be trusted, and whether it is active. */
export interface Pack {
  id: string;
  title: string;
  kind: 'sector' | 'cross-sector';
  version: string;
  /** The risk tier its rules run at. */
  tier: 1 | 2 | 3;
  /** Who signed it as its author, and as its approver. */
  signatures: { author?: string; approver?: string };
  /** Its tests: how many passed, and the names of any failing. */
  tests: { passed: number; failed: string[] };
  active: boolean;
  /** The ids of the packs it needs. */
  dependencies: string[];
  /** The words its screens use: its word for the subject, and its names for some roles. */
  vocabulary: {
    subject: { one: string; many: string };
    /** Its names for any core access roles it renames, such as its `<Gate role>` for Reviewer. */
    roles?: Partial<Record<AccessRole, string>>;
  };
}

/** One pack in full: its manifest, rules, calculators and versions. */
export interface PackDetail extends Pack {
  locales: string[];
  /** The smallest hardware profile it runs on. */
  profile: string;
  hash: string;
  rules: {
    id: string;
    parameter: string;
    limits: string;
    clause: string;
    /** When the rule took effect (an ISO date), and when it last decided a run. */
    effective: string;
    lastFired?: string;
  }[];
  calculators: { name: string; inputs: string[]; output: string }[];
  /** Each signed version, newest first, with its hash, signers and ledger position. */
  versions: { version: string; hash: string; signers: string[]; ledger: number }[];
}

/** A piece of evidence as read: its pages and what was read off them. */
export interface Evidence {
  id: string;
  name: string;
  /** The `<Document kind>` it was read as. */
  kind: string;
  /** Each page's image and its size in pixels. */
  pages: { image: string; width: number; height: number }[];
  /** The model that read it. */
  reader: string;
  observations: Observation[];
}

export interface ToolCall {
  id: string;
  name: string;
  input: string;
  output?: string;
  state: 'running' | 'done' | 'failed';
}

export interface Revision {
  /** The try this draft is (2 after one send-back). */
  try: number;
  /** What the reviewer objected to on the previous try. */
  objections: { by: string; text: string }[];
  /** Lines rewritten, added or taken out since the previous try. */
  changes: { removed?: string; added?: string }[];
}

export interface SignOffRequest {
  /** What was checked, each with its verdict and the citation numbers it rests on. */
  checks: { label: string; verdict: 'pass' | 'review' | 'fail'; cites?: number[] }[];
  /** Present when this draft is a later try after a send-back. */
  revision?: Revision;
  /** Who may approve and why. */
  gate?: Gate;
}

/** The pack a run was asked under: its name and version, and its names for the roles it renames. */
export interface RunPack {
  name: string;
  version: string;
  roles?: Partial<Record<AccessRole, string>>;
}

/** Who may approve a run at the gate, and why (web-screens.md, the sign-off panel's M2 states). */
export interface Gate {
  /** The core role that must decide; screens show the run's pack's name for it. */
  role: AccessRole;
  startedBy: { id: string; name: string };
  /** The run's starter may not approve it. */
  makerChecker: boolean;
  /** Under the two-person rule, who has approved so far; a second person's approval releases. */
  approvedBy?: { id: string; name: string }[];
  /** An authority rule's result, routing the approval to a higher role. */
  authority?: AuthorityResult;
  /** The pack the run was asked under; without it, screens use the working pack's names. */
  pack?: RunPack;
}

/** A file a run produced or a person added, as a file card shows it. */
export interface FileInfo {
  name: string;
  /** Its type, shown as a tag: docx, xlsx, pptx, pdf… */
  kind: string;
  /** Size in bytes. */
  size: number;
  /** SHA-256 of its content. */
  hash: string;
  classification?: string;
  state: 'uploading' | 'scanning' | 'parsing' | 'ready' | 'failed';
}

export interface Receipt {
  /** The run's fingerprint, shown short. */
  fingerprint: string;
  model: string;
  seconds: number;
  sources: number;
  signedBy?: string;
  /** Connections that left the machine during the run, as observed. */
  externalCalls?: number;
  /** Folds under the receipt: full provenance and each agent's own output, as markdown. */
  folds?: { title: string; body: string }[];
  /** What was released is classified as, in the pack's words. */
  classification?: string;
  /** The pack the run used, with the hash of the version installed. */
  pack?: { name: string; version: string; hash: string };
  /** The routing table: which model each role ran on. */
  routing?: { role: Role; model: string }[];
  /** Skills the run used, each with its version hash. */
  skills?: { name: string; version: string; hash: string }[];
  /** The decision's position in the ledger. */
  ledger?: number;
  /** The documents the run produced. */
  deliverables?: FileInfo[];
}

export interface Message {
  id: string;
  role: 'user' | 'response';
  text: string;
  at: Date;
  /** The run that produced a response. */
  runId?: string;
  /** The events of the run that produced a response, in order. */
  events?: RunEvent[];
  /** The response is complete (streamed to the end, stopped or failed). */
  finished?: boolean;
  /** A direct reply (no agent chain): its status line and the model that answered. */
  direct?: { status: string; model: string; seconds: number };
}

export interface Chat extends ChatSummary {
  messages: Message[];
}

/**
 * One event of a running answer, in arrival order. `at` is the server's time in milliseconds.
 * Status events carry the stage that is speaking and whether that stage is done.
 */
export type StreamEvent =
  | { type: 'status'; at: number; stage: Role | 'replan'; description: string; done?: boolean }
  | { type: 'delta'; at: number; text: string }
  | { type: 'tool'; at: number; call: ToolCall }
  | { type: 'source'; at: number; source: Source }
  | { type: 'sign-off'; at: number; request: SignOffRequest }
  | {
      type: 'decision';
      at: number;
      outcome: 'released' | 'withheld';
      by: string;
      /** Why it went back: a withheld decision with a reason is a return. */
      reason?: string;
    }
  | { type: 'receipt'; at: number; receipt: Receipt }
  | { type: 'done'; at: number }
  | { type: 'stopped'; at: number }
  | { type: 'error'; at: number; message: string; advice?: string };

/** An event in its place in its run: `seq` counts from 1 in each run (ADR-0035 §3). */
export type RunEvent = StreamEvent & { seq: number };

/** A run as the run store keeps it: everything that has happened so far, in order. */
export interface Run {
  id: string;
  chatId: string;
  question: string;
  events: RunEvent[];
  /** It ended (`done`, `stopped` or `error`); nothing more will happen. */
  finished: boolean;
}

/** The signed-in person. `pending` accounts wait for an admin to approve them. */
export interface User {
  id: string;
  name: string;
  email: string;
  role: 'admin' | 'user' | 'pending';
  /** A short status the person set from the user menu. */
  status?: { emoji?: string; message?: string };
}

/** A person as the admin People list shows them (admin F9). */
export interface AdminUser extends User {
  created: Date;
  lastActive: Date;
  /** The default picture or initials drawn from the name. */
  avatar?: 'default' | 'initials';
}

/** The plan's access roles (§7.3); packs rename them, and the screens show the pack's name. */
export type AccessRole =
  | 'admin'
  | 'author'
  | 'reviewer'
  | 'viewer'
  | 'auditor'
  | 'pack-author'
  | 'pack-approver'
  | 'skill-approver';

/** A person as the users and roles screen shows them (web-screens.md, /admin/users). */
export interface UserAccess {
  id: string;
  name: string;
  email: string;
  roles: AccessRole[];
  /** The names of the groups they are in. */
  groups: string[];
  lastSignIn?: Date;
  /** A locked person can't sign in. */
  locked: boolean;
}

/** A pending approval as the queue shows it (web-screens.md, /approvals). */
export interface Approval {
  runId: string;
  /** What is waiting: the run's question, and its subject's identifier when there is one. */
  question: string;
  subject?: string;
  /** The pack it was asked under. */
  pack: RunPack;
  classification?: string;
  /** The core role that must decide; screens show the run's pack's name for it. */
  gateRole: AccessRole;
  requestedBy: string;
  /** When the run reached the gate (an ISO time). */
  since: string;
  state: 'pending' | 'second-person' | 'higher-role';
  /** The higher role an authority rule routed it to. */
  higherRole?: string;
  /** The signed-in person holds the gate role, so it's theirs to decide. */
  forMe: boolean;
  /** The signed-in person asked for it. */
  mine: boolean;
}

/** The approvals the signed-in person may see, oldest first, and the access roles checked. */
export interface ApprovalQueue {
  approvals: Approval[];
  roles: AccessRole[];
}

/** The ledger's entry groups (master plan, Appendix B), by which its page filters. */
export type LedgerGroup =
  'run' | 'decisions' | 'calls' | 'evidence' | 'sign-off' | 'packs' | 'skills' | 'administration';

/** One ledger entry as the ledger page shows it (docs/architecture/ledger.md, Entries). */
export interface LedgerRecord {
  seq: number;
  /** UTC time with milliseconds. */
  at: string;
  /** One of the ledger's entry types, such as `approval.decision` or `checkpoint`. */
  type: string;
  group: LedgerGroup;
  /** Who acted: a person's name, or `system`. */
  actor: string;
  run?: string;
  case?: string;
  /** SHA-256 of what went in and of what came out, when the entry records one. */
  inputs?: string;
  outputs?: string;
  /** Short named strings: ids, reasons, times. */
  refs: Record<string, string>;
  /** The previous entry's hash, and this entry's. */
  prev: string;
  hash: string;
  /** A signed checkpoint covers it. */
  sealed: boolean;
}

/** The ledger as its page reads it: the latest entries in order, the chain's state, the checkpoint. */
export interface LedgerView {
  entries: LedgerRecord[];
  chain: { state: 'intact'; to: number } | { state: 'broken'; at: number } | { state: 'unchecked' };
  /** The latest signed checkpoint: the entry it signed, and when. */
  checkpoint?: { seq: number; at: string };
}

/** A decided run's evidence pack, as its export dialog shows it (web-screens.md, §7.16). */
export interface EvidencePack {
  runId: string;
  /** The zip's name. */
  name: string;
  /** What it holds: each part, what it is, and its hash when it has one. */
  holds: { part: string; detail: string; hash?: string }[];
  classification?: string;
  /** Its size in bytes. */
  size: number;
  /** The policy's decision on exporting it. */
  policy: { allowed: true } | { allowed: false; policy: string; reason: string };
}

/** A release looked up by its fingerprint (web-screens.md, /verify/[fingerprint]). */
export interface Verification {
  fingerprint: string;
  /** Released and unchanged, no record of it, or the ledger couldn't be checked. */
  result: 'released' | 'unknown' | 'unchecked';
  /** The release's ledger entry, and the chain checked from it. */
  entry?: number;
  chain?: { state: 'intact'; to: number } | { state: 'broken'; at: number };
  /** The latest signed checkpoint: the entry it signed, and when. */
  checkpoint?: { seq: number; at: string };
  /** When it was released, for anyone who checks. */
  releasedAt?: string;
  /** For a signed-in person: the run, its subject and who approved it. */
  release?: { runId: string; subject?: string; approver: string };
}

/** A verdict a band gives, or a test expects. */
export type BandVerdict = 'PASS' | 'REVIEW' | 'FAIL';

/** A rule as Pack Studio shows it (web-screens.md, /studio/[packId]); v1 edits band rules. */
export interface StudioRule {
  id: string;
  parameter: string;
  /** band, enum, presence, expression, date or authority. */
  type: string;
  unit?: string;
  /** How it reads, as written. */
  limits: string;
  /**
   * A band rule's bands, in order: each covers the values up to its limit, and the last, with no
   * limit, the rest; each gives a verdict, with its clause and disposition.
   */
  bands?: { upTo?: number; verdict: BandVerdict; clause: string; disposition?: string }[];
}

/** One of a pack's tests: a value for a rule, the verdict it should get and the one it got. */
export interface PackTest {
  id: string;
  name: string;
  rule: string;
  value: number;
  expect: BandVerdict;
  got: BandVerdict;
}

/** A pack's draft: its base version, its rules and tests, and what changed against the base. */
export interface Draft {
  packId: string;
  title: string;
  base: { version: string; hash: string };
  rules: StudioRule[];
  tests: PackTest[];
  changes: { rule: string; what: string; before: string; after: string }[];
}

/** Pack Studio's home: the packs the person may author, and whether they hold Pack Author. */
/**
 * A bundled component on the notices page (web-screens.md, /admin/notices), from the list the
 * build writes beside the app: a package the app imports, or a service it runs separately and
 * unmodified.
 */
export interface Notice {
  name: string;
  version: string;
  /** A package's declared SPDX licence; a service's licence is named in its notice. */
  licence?: string;
  use: 'imported' | 'service';
  /** A service's image, as it runs. */
  image?: string;
  /** Where its source is, an https address. */
  source?: string;
  /** Its licence text, and a service's notice before it. */
  text: string;
}

export interface StudioHome {
  packs: {
    id: string;
    title: string;
    /** The signed version, and any open draft: its base, how many changes, how many failing. */
    version: string;
    draft?: { base: string; changes: number; failing: number };
  }[];
  author: boolean;
  /** Whether the person holds Pack Approver, and the versions waiting for an approver. */
  approver: boolean;
  waiting: { packId: string; title: string; version: string; author: string; ledger: number }[];
}

/** One admin change, kept so every change can be traced (who, what, to whom). */
export interface LedgerEntry {
  at: Date;
  /** The admin's email. */
  by: string;
  /** Such as "user.add", "user.update", "user.delete", "user.restore". */
  action: string;
  /** What changed, by name or email; never a password. */
  target: string;
}

/** Permission switches by category; keys a group does not store fall back to defaults. */
export type StoredPermissions = Partial<
  Record<
    'workspace' | 'sharing' | 'access_grants' | 'chat' | 'features' | 'settings',
    Record<string, boolean>
  >
>;

/** A group of people with extra permissions (admin F54 to F92). */
export interface Group {
  id: string;
  name: string;
  description: string;
  /** Who may share resources to the group. */
  share: 'none' | 'members' | 'anyone';
  permissions: StoredPermissions;
  /** Member user ids. */
  members: string[];
}

export type GroupDraft = Pick<Group, 'name' | 'description' | 'share' | 'permissions'>;

/** A rating someone gave a model's answer (admin F114 to F132). */
export interface Feedback {
  id: string;
  userId: string;
  userName: string;
  chatId?: string;
  modelId: string;
  /** The other models in a side-by-side comparison. */
  siblings: string[];
  /** Won 1, draw 0, lost -1. */
  result: 1 | 0 | -1;
  /** The detailed rating, when given. */
  rating?: number;
  reason?: string;
  comment?: string;
  tags: string[];
  prompt?: string;
  response?: string;
  created: Date;
  updated: Date;
}

/** A model's standing from feedback (an Elo rating). */
export interface LeaderboardEntry {
  modelId: string;
  rating: number;
  won: number;
  lost: number;
  tags: { tag: string; count: number }[];
}

/** A server-side function (admin F133 to F168): read only in this build. */
export interface ServerFunction {
  id: string;
  name: string;
  type: 'pipe' | 'filter' | 'action' | 'event';
  version?: string;
  description?: string;
  /** The Python source. */
  content: string;
  enabled: boolean;
  /** For filters and actions: applies to every model. */
  global?: boolean;
  updated: Date;
  owner: { name: string; email: string };
}

/** Usage across everyone for the admin dashboard (admin F257 to F267); assistant messages only. */
export interface Analytics {
  totals: { messages: number; tokens: number; chats: number; users: number };
  /** Oldest first, one entry per day (YYYY-MM-DD). */
  daily: { date: string; messages: number }[];
  models: { id: string; name: string; messages: number; users: number; chats: number }[];
  users: { id: string; name: string; messages: number; tokens: number }[];
}

/** A note (notes F1 to F70); the content is Markdown. */
export interface Note {
  id: string;
  title: string;
  content: string;
  created: Date;
  updated: Date;
  owner: { name: string; email: string };
  /** Shared with this person to read only. */
  readOnly?: boolean;
}

/** A channel for shared conversation (channels F1 to F60). */
export interface Channel {
  id: string;
  name: string;
  description: string;
  /** Member user ids. */
  members: string[];
}

export interface ChannelMessage {
  id: string;
  channelId: string;
  userId: string;
  userName: string;
  content: string;
  at: Date;
  pinned: boolean;
  edited: boolean;
  /** Emoji → the user ids who reacted. */
  reactions: Record<string, string[]>;
  /** The message this one replies to. */
  replyTo?: string;
  /** The message whose thread this one belongs to. */
  threadId?: string;
}

/** A calendar (calendar F1 to F40); colour is a palette name such as "blue". */
export interface Calendar {
  id: string;
  name: string;
  color: string;
}

export interface CalendarEvent {
  id: string;
  calendarId: string;
  title: string;
  start: Date;
  end: Date;
  allDay: boolean;
  repeat: 'none' | 'daily' | 'weekly' | 'monthly' | 'yearly';
  reminder: 'none' | '0' | '5' | '10' | '15' | '30' | '60';
  location: string;
  description: string;
}

/** When an automation runs. */
export interface Schedule {
  kind: 'once' | 'hourly' | 'daily' | 'weekly' | 'weekdays' | 'monthly' | 'custom';
  /** HH:MM; for hourly only the minutes count. */
  time: string;
  /** 0 Sunday to 6 Saturday, for weekly. */
  weekday?: number;
  /** Minutes between runs, for custom. */
  every?: number;
}

/** A prompt run on a schedule (automations F1 to F40). */
export interface Automation {
  id: string;
  name: string;
  prompt: string;
  model: string;
  schedule: Schedule;
  /** Where each run's answer goes. */
  destination: 'chat' | 'channel';
  active: boolean;
  runs: { at: Date; chatId?: string }[];
}

export type AutomationDraft = Omit<Automation, 'id' | 'runs'> & { id?: string };

/** The workspace tabs, in the running app's order. */
export type WorkspaceTab = 'models' | 'prompts' | 'skills' | 'tools';

/** A custom model in the workspace (a preset over a base model). */
export interface WorkspaceModel {
  id: string;
  name: string;
  /** The model it builds on. */
  base?: string;
  description?: string;
  updated: Date;
  owner?: { name: string; email?: string };
  /** Switched on for chats. */
  enabled: boolean;
  /** Hidden from the model picker. */
  hidden: boolean;
  /** The person may change it. */
  writable: boolean;
  avatar?: string;
}

/** An item offered in a picker: a base model, collection, tool or skill. */
export interface WorkspaceItem {
  id: string;
  name: string;
  description?: string;
}

/** A saved prompt, used in chat as a slash command (workspace F88 to F99). */
export interface Prompt {
  id: string;
  name: string;
  /** Without the slash. */
  command: string;
  /** The live version's text. */
  content: string;
  tags: string[];
  active: boolean;
  updated: Date;
  owner?: { name: string; email?: string };
  writable: boolean;
  liveVersion: string;
}

/** One saved version of a prompt's text (F96). */
export interface PromptVersion {
  id: string;
  content: string;
  message?: string;
  author: { name: string };
  created: Date;
}

/** A skill: named markdown instructions a model or chat can switch on (workspace F100 to F106). */
export interface Skill extends WorkspaceItem {
  instructions: string;
  active: boolean;
  updated: Date;
  owner?: { name: string; email?: string };
  writable: boolean;
}

/** A tool: Python code a model can call (workspace F107 to F116). */
export interface Tool extends WorkspaceItem {
  /** The Python source. */
  content: string;
  /** From the code's header, when it names one. */
  version?: string;
  updated: Date;
  owner?: { name: string; email?: string };
  writable: boolean;
}

/** The person's own settings (chat-composer F91 to F104); each page saves its part. */
export interface UserSettings {
  /** The system prompt for new chats. */
  system?: string;
  /** Advanced model parameters left at Default are absent. */
  params?: Record<string, number | string | boolean>;
  /** Interface, notification and audio choices, by key. */
  ui?: Record<string, unknown>;
}

/** Something the assistant remembers about the person (chat-composer F98). */
export interface Memory {
  id: string;
  content: string;
  /** A fact about the person, or lasting context for later chats. */
  type: 'user' | 'context';
  path?: string;
  updated: Date;
}

export type MemoryDraft = Pick<Memory, 'content' | 'type' | 'path'>;

/** One day (or the week or running total it stands for) in the usage heat map. */
export interface UsageDay {
  /** YYYY-MM-DD. */
  date: string;
  messages: number;
  chats: number;
  tokens: number;
  /** Messages per model id. */
  models: Record<string, number>;
}

/** The person's own usage (chat-composer F101); token counts are estimates. */
export interface Usage {
  totals: {
    lifetimeTokens: number;
    peakDailyTokens: number;
    longestChatSeconds: number;
    currentStreak: number;
    longestStreak: number;
    totalChats: number;
    modelsUsed: number;
    messages: number;
    userMessages: number;
    assistantMessages: number;
  };
  /** Oldest first, one entry per day. */
  daily: UsageDay[];
  /** One entry per week, dated by its Monday. */
  weekly: UsageDay[];
  /** One running total per day. */
  cumulative: UsageDay[];
  insights: {
    averageTokensPerChat: number;
    averageMessagesPerActiveDay: number;
    userMessageShare: number;
    assistantMessageShare: number;
  };
  topModels: { id: string; messages: number; tokens: number }[];
  topTools: { name: string; count: number }[];
}

/** The person's profile (chat-composer F103). */
export interface Profile {
  name: string;
  bio?: string;
  /** Empty for "Prefer not to say", "male", "female", or the person's own words. */
  gender?: string;
  /** YYYY-MM-DD. */
  birthDate?: string;
  /** The default picture, initials drawn from the name, or an uploaded photo (a data URL). */
  avatar: { kind: 'default' } | { kind: 'initials' } | { kind: 'photo'; src: string };
  /** Values model system prompts can use as {{user.variables.key}}; keys are snake case. */
  variables: Record<string, string>;
}

/** What the model editor saves (the API takes the full record; see web-data-contract.md). */
export interface ModelRecord {
  id: string;
  name: string;
  base: string;
  params?: Record<string, unknown>;
  meta?: Record<string, unknown>;
}

/** A document collection (web-screens.md, /knowledge): documents that answers can cite. */
export interface Collection {
  id: string;
  name: string;
  description: string;
  /** Its documents that are indexed, so answers can cite them. */
  documents: number;
  /** Its documents still moving through ingest. */
  ingesting: number;
  /** When a document last finished ingest, if one has. */
  lastIngest?: Date;
  owner: { id: string; name: string };
}

/** The collections a person may read, and whether they may create one (an Admin or an owner). */
export interface CollectionList {
  collections: Collection[];
  mayCreate: boolean;
}

/** Where a document is in ingest; a failed one says why in `reason`. */
export type IngestState = 'uploading' | 'scanning' | 'parsing' | 'indexed' | 'failed';

/** A document in a collection, as its table and its file card show it. */
export interface CollectionDocument {
  id: string;
  name: string;
  /** Its type, from its name, shown as a tag: pdf, docx, txt… */
  kind: string;
  /** In bytes. */
  size: number;
  /** SHA-256 of its content, in hex. */
  hash: string;
  state: IngestState;
  reason?: string;
  added: Date;
  addedBy: string;
}

/** What a collection accepts: its file types (extensions without the dot) and largest file. */
export interface UploadLimits {
  kinds: string[];
  maxBytes: number;
}

/** A collection with its documents, newest first, as its page shows it. */
export interface CollectionView {
  collection: Collection;
  documents: CollectionDocument[];
  limits: UploadLimits;
  /** Whether the signed-in person may upload here: its owner or an Admin. */
  mayUpload: boolean;
}

/** An upload's outcome: the new document, or the one already holding the same content. */
export interface Upload {
  document: CollectionDocument;
  duplicate: boolean;
}

/** Where an installed skill came from (web-screens.md, /admin/skills). */
export type SkillSource = 'built-in' | 'pack' | 'organisation' | 'third-party';

/** A draft is tried before anyone approves it; disabling takes effect at once. */
export type SkillStatus = 'draft' | 'approved' | 'disabled';

/** Whom an approval covers: the whole organisation, or the named groups. */
export type SkillScope = 'organisation' | string[];

/**
 * What a skill may do, as its SKILL.md declares it: whether it reads the documents its user may
 * open, the tools it may call, the packs it needs, each with its risk tier, the scripts it may run
 * and the hosts it may reach.
 */
export interface SkillPermissions {
  documents: boolean;
  tools: string[];
  packs: { id: string; title: string; tier: number }[];
  scripts: string[];
  network: string[];
}

/** An installed skill as the Skills page lists it (web-screens.md, /admin/skills). */
export interface InstalledSkill {
  id: string;
  name: string;
  description: string;
  source: SkillSource;
  version: string;
  /** The SHA-256 of its files, in hex. */
  hash: string;
  status: SkillStatus;
  /** Whom it's approved for; while a second approver is awaited, whom the first chose. */
  scope?: SkillScope;
  permissions: SkillPermissions;
  /** Two when it needs a tier-3 pack, runs scripts or reaches the network (§7.27); else one. */
  approversNeeded: 1 | 2;
  /** Who has approved this version so far, in order. */
  approvers: string[];
  installedBy: string;
  installed: Date;
}

/** An install's steps (§7.27), each with its result once it's done. The last leaves a draft. */
export type SkillInstallStep =
  | { step: 'validate'; name: string; version: string; files: number }
  | { step: 'scan'; findings: SkillDetail['findings'] }
  | { step: 'permissions'; permissions: SkillPermissions }
  | { step: 'dependencies' }
  | { step: 'draft'; skill: InstalledSkill; ledger: number };

/** Everything about one skill before anyone approves it (web-screens.md, /admin/skills/[skillId]). */
export interface SkillDetail {
  skill: InstalledSkill;
  /** Its SKILL.md as installed: untrusted text, shown only once sanitised. */
  instructions: string;
  /** Every file as installed, as untrusted as its instructions. */
  files: { path: string; size: number; text: string }[];
  /** What the scan noticed: a flag is for the approver to weigh, a note is for information. */
  findings: { level: 'flag' | 'note'; file: string; text: string }[];
  /** Its tests, each with its result once it has run. */
  tests: { name: string; passed?: boolean }[];
  /** Its versions, newest first. */
  versions: { version: string; hash: string; installed: Date }[];
  /** Its ledger entries, oldest first. */
  ledger: { seq: number; type: string; at: string; actor: string }[];
  /** Whether the signed-in person may approve it: they hold Skill Approver. */
  mayApprove: boolean;
}

/** Where screens get their data. The fake replay implements it now; the API client later. */
export interface DataSource {
  /** The person signed in on this device, or undefined. A load function passes its own fetch. */
  currentUser(fetch?: typeof globalThis.fetch): Promise<User | undefined>;
  /** The password goes only to the backend: never logged, stored or put in a URL. */
  signIn(email: string, password: string): Promise<User>;
  signUp(name: string, email: string, password: string): Promise<User>;
  signOut(): Promise<void>;
  /** Whether the server has no account yet, so the first sign-up creates the admin. */
  setupStatus(): Promise<{ firstAccount: boolean }>;
  createFirstAccount(name: string, email: string, password: string): Promise<User>;
  listChats(): Promise<ChatSummary[]>;
  getUserSettings(): Promise<UserSettings>;
  /** Merges the given parts into the saved settings; interface choices merge by key. */
  saveUserSettings(change: UserSettings): Promise<void>;
  /** Sets or, with undefined, clears the person's status. */
  setStatus(status: { emoji?: string; message?: string } | undefined): Promise<void>;
  /** How many people are signed in now. */
  activeUsers(): Promise<number>;
  /** Everyone with an account, the signed-in admin first (admin only). */
  listUsers(): Promise<AdminUser[]>;
  /** The packs the signed-in person may author, with their drafts (Pack Studio's home). */
  listStudio(): Promise<StudioHome>;
  /** Starts a draft from a pack's signed version; refused without the Pack Author role. */
  startDraft(packId: string): Promise<Draft>;
  /** A pack's open draft, or undefined. */
  getDraft(packId: string): Promise<Draft | undefined>;
  /**
   * Changes one band's limit in a draft, giving the draft back with its tests rerun. A limit that
   * isn't a number or doesn't sit between its neighbours' is refused as a `FieldError`.
   */
  setBandLimit(packId: string, ruleId: string, band: number, upTo: number): Promise<Draft>;
  /**
   * Signs a draft whose tests all pass as a new version by its author, giving its version, hash
   * and ledger entry; refused when nothing changed or a test fails. A version that isn't three
   * numbers or doesn't come after the base is refused as a `FieldError`.
   */
  signDraft(
    packId: string,
    version: string,
  ): Promise<{ version: string; hash: string; ledger: number }>;
  /**
   * Adds a Pack Approver's signature to a version its author signed, making it installable, and
   * gives the ledger entry; refused without the role, from its author, or for a version not waiting.
   */
  approveVersion(packId: string, version: string): Promise<{ ledger: number }>;
  /** Looks a release up by its fingerprint, at the ledger position its code carries if given. */
  verifyRelease(fingerprint: string, at?: number): Promise<Verification>;
  /** A decided run's evidence pack, or undefined for a run not yet decided. */
  getEvidencePack(runId: string): Promise<EvidencePack | undefined>;
  /** Builds the pack, writing an `export` ledger entry; a denied export is refused, saying why. */
  exportEvidencePack(runId: string): Promise<{ file: FileInfo; ledger: number }>;
  /** The ledger's latest entries, the chain's state and the latest checkpoint. */
  listLedger(): Promise<LedgerView>;
  /** The pending approvals the signed-in person may see, oldest first (the approval queue). */
  listApprovals(): Promise<ApprovalQueue>;
  /** Everyone's access roles, groups, last sign-in and lock, the signed-in admin first. */
  listAccess(): Promise<UserAccess[]>;
  /** The signed-in person's own access roles, none when signed out, for the screens' own checks. */
  myAccessRoles(): Promise<AccessRole[]>;
  /**
   * Sets a person's access roles, giving them back with the `config.change` ledger entry written.
   * Taking Admin from the last unlocked Admin is refused, saying why.
   */
  setAccessRoles(id: string, roles: AccessRole[]): Promise<{ person: UserAccess; ledger: number }>;
  /** Locks or unlocks a person, as setAccessRoles does; locking the last unlocked Admin is refused. */
  setLocked(id: string, locked: boolean): Promise<{ person: UserAccess; ledger: number }>;
  /**
   * The bundled components' notices, from the list the build writes beside the app; a list that
   * isn't shaped as one is refused, saying so. A load function passes its own fetch.
   */
  listNotices(fetch?: typeof globalThis.fetch): Promise<Notice[]>;
  /** The password goes only to the backend: never logged, stored or put in a URL. */
  addUser(person: {
    name: string;
    email: string;
    password: string;
    role: User['role'];
  }): Promise<AdminUser>;
  /** A new password is optional; it goes only to the backend. */
  updateUser(
    id: string,
    change: {
      name: string;
      email: string;
      role: User['role'];
      password?: string;
      avatar?: 'default' | 'initials';
    },
  ): Promise<void>;
  deleteUser(id: string): Promise<void>;
  /** Brings back a person deleted in this session (the Undo after a delete). */
  restoreUser(id: string): Promise<void>;
  /** What a person can reach, by name: groups, models, knowledge (collections) and tools. */
  previewAccess(id: string): Promise<{
    groups: string[];
    models: string[];
    knowledge: string[];
    tools: string[];
  }>;
  listGroups(): Promise<Group[]>;
  createGroup(draft: GroupDraft): Promise<Group>;
  updateGroup(id: string, draft: GroupDraft): Promise<void>;
  deleteGroup(id: string): Promise<void>;
  /** Brings back a group deleted in this session (the Undo after a delete). */
  restoreGroup(id: string): Promise<void>;
  setGroupMember(groupId: string, userId: string, member: boolean): Promise<void>;
  /** The groups a person belongs to. */
  userGroups(userId: string): Promise<Group[]>;
  /** The permissions everyone with the user role has, as stored. */
  getDefaultPermissions(): Promise<StoredPermissions>;
  saveDefaultPermissions(permissions: StoredPermissions): Promise<void>;
  /** Each rated model's standing. */
  leaderboard(): Promise<LeaderboardEntry[]>;
  /** Feedback, newest first. */
  listFeedback(): Promise<Feedback[]>;
  deleteFeedback(id: string): Promise<void>;
  /** Brings back feedback deleted in this session (the Undo after a delete). */
  restoreFeedback(id: string): Promise<void>;
  /** A model's wins and losses per day over the last `days` (0 for all time), oldest first. */
  modelActivity(
    modelId: string,
    days: number,
  ): Promise<{ date: string; won: number; lost: number }[]>;
  /** Server-side functions (read only in this build). */
  listFunctions(): Promise<ServerFunction[]>;
  getFunction(id: string): Promise<ServerFunction | undefined>;
  /** An admin settings panel's stored values, by key (unset keys use the panel's defaults). */
  getAdminSettings(panel: string): Promise<Record<string, unknown>>;
  /** Merges the given values into the panel's stored values. */
  saveAdminSettings(panel: string, values: Record<string, unknown>): Promise<void>;
  /** An admin export's file text (config and chats as JSON, users as CSV); undefined when this
   * server cannot export it. Every export is logged. */
  exportAdminData(kind: 'config' | 'chats' | 'users' | 'database'): Promise<string | undefined>;
  /** Replaces the admin settings with an imported config; returns the previous one for undo. */
  importAdminConfig(
    config: Record<string, Record<string, unknown>>,
  ): Promise<Record<string, Record<string, unknown>>>;
  /** Upload and index maintenance (Documents' Danger Zone); resets cannot be undone. Logged. */
  adminMaintenance(task: 'reset-uploads' | 'reset-vectors' | 'reindex'): Promise<void>;
  /** Everyone's usage over the last `days` days (0 for all time). */
  getAnalytics(days: number): Promise<Analytics>;
  /** The person's notes and notes shared with them, newest first. */
  listNotes(): Promise<Note[]>;
  getNote(id: string): Promise<Note | undefined>;
  createNote(draft: { title: string; content: string }): Promise<Note>;
  updateNote(id: string, draft: { title: string; content: string }): Promise<void>;
  deleteNote(id: string): Promise<void>;
  /** Brings back a note deleted in this session (the Undo after a delete). */
  restoreNote(id: string): Promise<void>;
  /** A clearer rewrite of a note's text, streamed in pieces (the model's answer). */
  enhanceNote(content: string, signal?: AbortSignal): AsyncIterable<string>;
  listChannels(): Promise<Channel[]>;
  getChannel(id: string): Promise<Channel | undefined>;
  createChannel(draft: { name: string; description: string }): Promise<Channel>;
  /** Removes a channel and its messages (logged as an admin change). */
  deleteChannel(id: string): Promise<void>;
  /** A channel's messages, oldest first. */
  listChannelMessages(channelId: string): Promise<ChannelMessage[]>;
  sendChannelMessage(
    channelId: string,
    draft: { content: string; replyTo?: string; threadId?: string },
  ): Promise<ChannelMessage>;
  editChannelMessage(id: string, content: string): Promise<void>;
  deleteChannelMessage(id: string): Promise<void>;
  pinChannelMessage(id: string, pinned: boolean): Promise<void>;
  /** Adds the signed-in person's reaction, or takes it back if already there. */
  reactChannelMessage(id: string, emoji: string): Promise<void>;
  /** Who else is typing in a channel right now (names). */
  channelTyping(channelId: string): Promise<string[]>;
  /** The playground's raw model call, streamed in pieces: a chat turn or a text completion. */
  playgroundStream(
    input:
      | {
          kind: 'chat';
          system: string;
          messages: { role: 'user' | 'assistant'; content: string }[];
          model: string;
        }
      | { kind: 'completion'; prompt: string; model: string },
    signal?: AbortSignal,
  ): AsyncIterable<string>;
  listCalendars(): Promise<Calendar[]>;
  createCalendar(draft: { name: string; color: string }): Promise<Calendar>;
  listEvents(): Promise<CalendarEvent[]>;
  /** Adds an event, or replaces the one with the same id. */
  saveEvent(event: Omit<CalendarEvent, 'id'> & { id?: string }): Promise<CalendarEvent>;
  deleteEvent(id: string): Promise<void>;
  /** Brings back an event deleted in this session (the Undo after a delete). */
  restoreEvent(id: string): Promise<void>;
  listAutomations(): Promise<Automation[]>;
  getAutomation(id: string): Promise<Automation | undefined>;
  /** Adds an automation, or updates the one with the same id. */
  saveAutomation(draft: AutomationDraft): Promise<Automation>;
  deleteAutomation(id: string): Promise<void>;
  /** Brings back an automation deleted in this session (the Undo after a delete). */
  restoreAutomation(id: string): Promise<void>;
  /** Runs an automation now (the fake records a run without calling a model). */
  runAutomation(id: string): Promise<void>;
  /** A person's chats, newest first (the admin chats view). */
  userChats(id: string): Promise<ChatSummary[]>;
  /** Admin changes, newest first. */
  adminLedger(): Promise<LedgerEntry[]>;
  getProfile(): Promise<Profile>;
  /** Saves the profile; the name also renames the signed-in person. */
  saveProfile(profile: Profile): Promise<void>;
  /** Both passwords go only to the backend: never logged, stored or put in a URL. */
  changePassword(current: string, next: string): Promise<void>;
  getUsage(): Promise<Usage>;
  /** Every chat with its messages, archived ones included, for a JSON export. */
  exportChats(): Promise<Chat[]>;
  /** Adds chats from an export; returns how many were added. */
  importChats(chats: Pick<Chat, 'title' | 'messages'>[]): Promise<number>;
  /** Moves every chat into the archive. */
  archiveAllChats(): Promise<void>;
  deleteAllChats(): Promise<void>;
  /** Archived chats, newest first. */
  listArchivedChats(): Promise<ChatSummary[]>;
  unarchiveChat(id: string): Promise<void>;
  unarchiveAllChats(): Promise<void>;
  deleteChat(id: string): Promise<void>;
  /** The person's memories, most recently changed first. */
  listMemories(): Promise<Memory[]>;
  addMemory(draft: MemoryDraft): Promise<Memory>;
  updateMemory(id: string, draft: MemoryDraft): Promise<void>;
  deleteMemory(id: string): Promise<void>;
  clearMemories(): Promise<void>;
  /** How many items each workspace tab holds. */
  workspaceCounts(): Promise<Record<WorkspaceTab, number>>;
  listModels(): Promise<WorkspaceModel[]>;
  /** The models a custom model can build on. */
  listBaseModels(): Promise<WorkspaceItem[]>;
  listPrompts(): Promise<Prompt[]>;
  getPrompt(id: string): Promise<Prompt | undefined>;
  /** Creates a prompt; its first version is live. */
  createPrompt(draft: {
    name: string;
    command: string;
    content: string;
    tags: string[];
  }): Promise<Prompt>;
  updatePrompt(
    id: string,
    change: { name: string; command: string; tags: string[] },
  ): Promise<void>;
  setPromptActive(id: string, active: boolean): Promise<void>;
  deletePrompt(id: string): Promise<void>;
  /** Newest first. */
  listVersions(id: string): Promise<PromptVersion[]>;
  addVersion(
    id: string,
    version: { content: string; message?: string; live: boolean },
  ): Promise<void>;
  setLiveVersion(id: string, version: string): Promise<void>;
  /** Rejects for the live version. */
  deleteVersion(id: string, version: string): Promise<void>;
  listTools(): Promise<Tool[]>;
  getTool(id: string): Promise<Tool | undefined>;
  /** Creates a tool; rejects when the id is taken. */
  createTool(draft: {
    id: string;
    name: string;
    description: string;
    content: string;
  }): Promise<Tool>;
  updateTool(
    id: string,
    change: { name: string; description: string; content: string },
  ): Promise<void>;
  deleteTool(id: string): Promise<void>;
  /** Every skill the person can see, switched off ones too. */
  listSkills(): Promise<Skill[]>;
  getSkill(id: string): Promise<Skill | undefined>;
  /** Creates a skill, switched on; rejects when the id is taken. */
  createSkill(draft: {
    id: string;
    name: string;
    description: string;
    instructions: string;
  }): Promise<Skill>;
  updateSkill(
    id: string,
    change: { name: string; description: string; instructions: string },
  ): Promise<void>;
  setSkillActive(id: string, active: boolean): Promise<void>;
  deleteSkill(id: string): Promise<void>;
  /** Creates a custom model; rejects when the id is taken. */
  saveModel(model: ModelRecord): Promise<WorkspaceModel>;
  getChat(id: string): Promise<Chat | undefined>;
  /** Asks a question in a chat: starts a run and returns its id. */
  ask(chatId: string, question: string): Promise<string>;
  /** A run as it stands, or undefined. */
  getRun(id: string): Promise<Run | undefined>;
  /** A piece of evidence with its pages and observations, or undefined. */
  getEvidence(id: string): Promise<Evidence | undefined>;
  /** The cases, newest activity first, with the pack's word for their subject. */
  listCases(): Promise<CaseList>;
  /** What the egress monitor, the canary and the surface audit say now. */
  getSovereignty(): Promise<Sovereignty>;
  /** The installed packs. */
  listPacks(): Promise<Pack[]>;
  /** One pack in full, or undefined. */
  getPack(id: string): Promise<PackDetail | undefined>;
  /**
   * Activates or deactivates a pack, giving it back with the ledger entry written. Activating one
   * without its approver's signature, with a failing test or a missing dependency is refused.
   */
  setPackActive(id: string, active: boolean): Promise<{ pack: Pack; ledger: number }>;
  /** The working pack, whose words the screens use. */
  getWorkingPack(): Promise<Pack>;
  /** Makes an active pack the working pack; an inactive one is refused. */
  setWorkingPack(id: string): Promise<Pack>;
  /** The collections the person may read, newest first, and whether they may create one. */
  listCollections(): Promise<CollectionList>;
  /**
   * The collections as `listCollections` gives them, then again after each change (a document
   * moving through ingest, a collection created) until the signal aborts.
   */
  watchCollections(signal?: AbortSignal): AsyncIterable<CollectionList>;
  /**
   * Creates a collection the person owns. A blank name is a `FieldError`; a person who is neither
   * an Admin nor a collection's owner is refused.
   */
  createCollection(input: { name: string; description: string }): Promise<Collection>;
  /**
   * A collection with its documents, then again after each change until the signal aborts; for
   * one that doesn't exist or can't be read, undefined, once.
   */
  watchCollection(id: string, signal?: AbortSignal): AsyncIterable<CollectionView | undefined>;
  /**
   * Uploads a file into a collection, refusing a type or size outside its limits and a person who
   * isn't its owner or an Admin. The document then moves through ingest on its own (scanning,
   * parsing, then indexed, or failed with the reason), seen through `watchCollection`. Content the
   * collection already holds isn't added again: the document holding it comes back as a duplicate.
   */
  uploadDocument(collection: string, file: File): Promise<Upload>;
  /** The installed skills (WP-SK-05), built-in first, for an Admin or a Skill Approver. */
  listInstalledSkills(): Promise<InstalledSkill[]>;
  /** One installed skill in full, or undefined. */
  getInstalledSkill(id: string): Promise<SkillDetail | undefined>;
  /**
   * Installs a skill from its folder's files, or from one zip, as a draft, for an Admin or a Skill
   * Approver, writing `skill.install`. Each step comes with its result; an error is the reason the
   * step under way was refused, and nothing is kept. Aborting before the last step keeps nothing.
   */
  installSkill(files: File[], signal?: AbortSignal): AsyncIterable<SkillInstallStep>;
  /**
   * A Skill Approver's approval of a draft or disabled skill, for the organisation or chosen groups
   * (by id), writing `skill.approve`. A skill needing two approvers waits for someone else's; the
   * same person twice, or anyone without the role, is refused.
   */
  approveSkill(id: string, scope: SkillScope): Promise<{ skill: InstalledSkill; ledger: number }>;
  /** Disables an approved skill at once, writing `skill.disable`. */
  disableSkill(id: string): Promise<{ skill: InstalledSkill; ledger: number }>;
  /** Removes an installed skill, writing `skill.uninstall`; a built-in or pack skill is refused. */
  uninstallSkill(id: string): Promise<{ ledger: number }>;
  /** A case with its history, or undefined. */
  getCase(id: string): Promise<Case | undefined>;
  /** A run's assessment, or undefined when no rules applied to it. */
  getAssessment(runId: string): Promise<Assessment | undefined>;
  /** Accepts an observation as read, recording who and when; an earlier record stays. */
  verifyObservation(evidenceId: string, observationId: string): Promise<Observation>;
  /** Corrects an observation not yet verified, keeping what was read; refusals are `FieldError`s. */
  correctObservation(
    evidenceId: string,
    observationId: string,
    value: string,
    unit?: string,
  ): Promise<Observation>;
  /**
   * The run's events after `after`, then each new one as it happens, until the run ends or the
   * signal aborts. Ending before the run does means the connection dropped (see `watchRun`).
   * Rejects for a run that doesn't exist.
   */
  followRun(id: string, after: number, signal?: AbortSignal): AsyncIterable<RunEvent>;
  /** Ends a live run with `stopped`. */
  cancelRun(id: string): Promise<void>;
  /**
   * Records the signed-in person's decision on a run waiting for sign-off; rejects otherwise.
   * A reason with `withheld` returns the work; a blank reason is refused.
   */
  decide(runId: string, outcome: 'released' | 'withheld', reason?: string): Promise<void>;
}

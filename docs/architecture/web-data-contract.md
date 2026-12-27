---
title: Web data contract
type: architecture
status: planned
owner: R3
updated: 2026-12-27
covers:
  - apps/web/src/lib/data/
tags: [4ce, architecture, frontend]
---

# Web data contract

What the web app needs from the 4CE backend, as the screens read it. The screens import only `$lib/data` (`apps/web/src/lib/data/`). Today that module returns a **fake source** that replays a scripted answer in the browser, with no network calls, except that a dev build takes sign-in, the session and sign-out from the 4CE server ([ADR-0046](../adr/0046-connect-screens-to-the-server-one-at-a-time.md)). The backend plugs in by implementing the same `DataSource` interface in that one module, call by call, without changing a screen. The types in [`types.ts`](../../apps/web/src/lib/data/types.ts) are the source of truth; this page explains them.

**Stand-in values.** The fake's ids, hashes and fingerprints are made up. One that names a key, a token or a secret is plainly fake, a visible pattern or a short word, such as the ledger checkpoint's `key` (`'4ce0'.repeat(16)`), never a random-looking value: the secrets scan reads that as a real secret ([ADR-0047](../adr/0047-ignore-one-gitleaks-finding-on-stand-in-data.md)).

## Interface

| Call | Returns | Used by |
| --- | --- | --- |
| `listChats()` | `ChatSummary[]`, newest first: id, title, updated time and the last run's outcome | the sidebar's chat list and its run markers |
| `getUserSettings()` / `saveUserSettings(change)` | the person's own settings (`UserSettings`: system prompt, advanced parameters left at Default are absent, interface choices by key); saving merges the given parts, and interface choices merge by key | the settings dialog's pages |
| `setStatus(status \| undefined)` | sets or clears the short status shown in the user menu (on `User.status`) | the user menu's status dialog |
| `activeUsers()` | how many people are signed in now | the user menu's active count |
| `listUsers()` / `addUser(person)` / `updateUser(id, change)` / `deleteUser(id)` / `restoreUser(id)` | everyone with an account (`AdminUser`: role, joined and last-active times), the signed-in admin first; passwords given here go only to the backend and are never kept; a delete can be undone in the same session | the admin People list and its dialogs |
| `listGroups()` / `createGroup(draft)` / `updateGroup(id, draft)` / `deleteGroup(id)` / `restoreGroup(id)` / `setGroupMember(group, user, on)` / `userGroups(user)` | groups (`Group`: name, description, who may share to it, stored permissions, member ids); members change at once; a delete can be undone in the same session | the admin Groups tab and group editor |
| `getDefaultPermissions()` / `saveDefaultPermissions(p)` | the permissions everyone with the user role has, as stored; missing keys fall back to built-in defaults (`lib/ui/permissions.ts`); the chat key `tool_settings` maps to the API's per-tool settings permission | the default permissions editor |
| `leaderboard()` / `listFeedback()` / `deleteFeedback(id)` / `restoreFeedback(id)` / `modelActivity(model, days)` | model standings (`LeaderboardEntry`: Elo rating, wins, losses, top tags), feedback records (`Feedback`: result won/draw/lost, detailed rating, reason, comment, tags, prompt and response), and a model's wins and losses per day (0 days = all time); a delete can be undone in the same session | the admin Evaluations pages |
| `listFunctions()` / `getFunction(id)` | server-side functions (`ServerFunction`: type pipe/filter/action/event, version, description, code, enabled, global, owner), read only in this build; saving, enabling and running wait for the 4CE server | the admin Functions pages |
| `previewAccess(id)` | what a person (or group) can reach, by name: groups, models, knowledge (the collections), tools | the admin access preview |
| `getAdminSettings(panel)` / `saveAdminSettings(panel, values)` | an admin settings panel's stored values by key, merged on save (unset keys use the panel's defaults in `lib/ui/admin-panels.ts`); logged | the admin settings tabs |
| `exportAdminData(kind)` / `importAdminConfig(config)` | admin exports (config and chats as JSON, users as CSV; the database file only where supported) and a config import that returns the previous config for undo; each logged | the admin Database tab |
| `adminMaintenance(task)` | Documents' Danger Zone: reset uploads, reset vectors (both permanent) or reindex; logged | the admin Documents tab |
| `getAnalytics(days)` | everyone's usage for the admin dashboard (`Analytics`: totals, daily assistant messages, messages by model and by person); 0 days = all time | the admin Analytics tab |
| `listNotes()` / `getNote(id)` / `createNote(draft)` / `updateNote(id, draft)` / `deleteNote(id)` / `restoreNote(id)` / `enhanceNote(content, signal?)` | notes (`Note`: title, Markdown content, owner, read-only flag); a delete can be undone in the same session; Enhance streams a rewrite like an answer | the notes pages |
| `listChannels()` / `getChannel(id)` / `createChannel(draft)` / `deleteChannel(id)` and the `ChannelMessage` calls (`list`, `send`, `edit`, `delete`, `pin`, `react`) / `channelTyping(id)` | channels and their messages (reactions by emoji, replies, pins, edits); channel deletes are logged; typing is simulated presence | the channel pages |
| `playgroundStream(input, signal?)` | the playground's raw model call (a chat turn with system instructions, or a text completion), streamed in pieces | the playground pages |
| `listCalendars()` / `createCalendar(draft)` / `listEvents()` / `saveEvent(event)` / `deleteEvent(id)` / `restoreEvent(id)` | calendars (name, colour) and events (times, all day, repeat, reminder, location, description); a delete can be undone in the same session | the calendar page |
| `listAutomations()` / `getAutomation(id)` / `saveAutomation(draft)` / `deleteAutomation(id)` / `restoreAutomation(id)` / `runAutomation(id)` | scheduled prompts (`Automation`: prompt, model, `Schedule`, destination, active, runs); a delete can be undone in the same session; the fake records runs without calling a model | the automations pages |
| `userChats(id)` | a person's chats for the admin chats view (the fake has chats only for the signed-in person); `updateUser` also takes an avatar choice (default picture or initials) | the admin People list |
| `adminLedger()` | every admin change, newest first (`LedgerEntry`: when, by whom, action, target; never a password) | the admin pages' change trail |
| `getProfile()` / `saveProfile(profile)` | the person's profile (`Profile`: name, bio, gender, birth date, avatar kind, user variables); saving the name renames the signed-in person | the Account page |
| `changePassword(current, next)` | changes the password; both go only to the backend, never logged, stored or put in a URL | the Account page |
| `getUsage()` | the person's usage (`Usage`): totals, a per-day heat map with weekly and running totals, insights, top models and tools; token counts are estimates | the Usage page |
| `exportChats()` / `importChats(chats)` / `archiveAllChats()` / `deleteAllChats()` | every chat with its messages (archived included) for a JSON export; importing adds chats and returns how many; archiving hides them from `listChats()` | the Data Controls page |
| `listArchivedChats()` / `unarchiveChat(id)` / `unarchiveAllChats()` / `deleteChat(id)` | archived chats newest first; unarchiving returns a chat to `listChats()`; deleting removes it for good | the Archived Chats page |
| `listMemories()` / `addMemory(draft)` / `updateMemory(id, draft)` / `deleteMemory(id)` / `clearMemories()` | the person's memories (`Memory`: content, type `user` or `context`, optional path, updated time), most recently changed first | the Personalization page |
| `getChat(id)` | `Chat` with its `messages`, or `undefined`; a response carries its `runId`, and its text, events and `finished` are its run's as far as it has got | the conversation screen (`/c/[id]`) |
| `ask(chatId, question)` | starts a run and returns its id; the question and its answer stay with the chat | the composer |
| `getRun(id)` | the `Run` as it stands (id, chat, question, numbered events, finished), or `undefined` | every run screen; the run view (`/runs/[runId]`) |
| `getEvidence(id)` | an `Evidence`: name, the `<Document kind>` it was read as, its pages (image and size), the reader's model, and its `Observation`s (number in reading order, page, box as fractions of the page, label, value, unit, the units of its parameter's dimension, confidence, who verified it and when, and what was read once corrected), or `undefined` | evidence review (`/evidence/[evidenceId]`) |
| `verifyObservation(evidenceId, observationId)` | the `Observation`, accepted as read by the signed-in person now; an earlier record stays. Refused for an unknown evidence or observation | evidence review's Verify |
| `getSovereignty()` | a `Sovereignty`: the external connections counted (absent when the egress monitor isn't running) and the last sample's time, the canary's last result and time, the surface audit (each surface's verdict and, when failing, why) and its time, whether outbound traffic is denied by default, and each connector or web broker switched on with where it may reach | the Sovereignty page (`/sovereignty`) |
| `listPacks()` | each installed `Pack`: id, title, kind (sector or cross-sector), version, risk tier, signatures (author, approver), tests (passed, the names of any failing), active, the ids of the packs it needs, and its vocabulary (its word for the subject, and its names for any access roles it renames, such as its `<Gate role>` for Reviewer) | the pack registry (`/packs`) |
| `getPack(id)` | a `PackDetail`: the `Pack` with its locales, minimum hardware profile and hash, its rules (id, parameter, limits, clause, effective date, last fired), its calculators (name, inputs, output) and its signed versions newest first (version, hash, signers, ledger position), or `undefined` | the pack detail (`/packs/[packId]`) |
| `setPackActive(id, active)` | the `Pack` switched and the ledger entry written (`pack.activate` or `pack.deactivate`). Activating one without its approver's signature, with a failing test or with a needed pack inactive is refused, saying why | the pack registry's Activate and Deactivate |
| `getWorkingPack()` | the working `Pack`, whose `vocabulary` (for now its word for the subject) the screens use | the pack switcher, the shell |
| `setWorkingPack(id)` | the `Pack` made the working pack; one that isn't active is refused | the pack switcher |
| `listCollections()` / `watchCollections(signal?)` | a `CollectionList`: the `Collection`s the person may read, newest first (id, name, description, how many documents are indexed and how many are still in ingest, when a document last finished ingest, the owner), and whether they may create one (an Admin or a collection's owner). Watching gives the list now, then again after each change, until the signal aborts | the collections page (`/knowledge`) and the model editor's Knowledge picker |
| `createCollection({name, description})` | the `Collection` made, owned by the signed-in person. A blank name is a `FieldError`; a person who is neither an Admin nor an owner is refused | the New collection dialog |
| `watchCollection(id, signal?)` | a `CollectionView`: the `Collection`, its `CollectionDocument`s newest first (name, kind, size, content hash, `IngestState` and a failure's reason, when it was added and by whom), the `UploadLimits` (file types and largest size) and whether the person may upload (its owner or an Admin); then again after each change, until the signal aborts. `undefined`, once, for a collection that doesn't exist | the collection page (`/knowledge/[collectionId]`) |
| `uploadDocument(collection, file)` | an `Upload`: the new document, `uploading`, which then moves through ingest on its own: `scanning`, `parsing`, then `indexed`, or `failed` with the reason. Content the collection already holds, by its SHA-256, isn't added again: the document holding it comes back as a duplicate. A type or size outside the limits, or a person who isn't the owner or an Admin, is refused, saying why. Each stored file writes `file.write` | the collection page's upload area |
| `listStudio()` / `startDraft(packId)` / `getDraft(packId)` | Pack Studio: a `StudioHome` (the packs the signed-in person may author, each with its signed version and any open draft's base, changes and failing tests, and whether they hold Pack Author); a `Draft` (the pack, its base version and hash, its `StudioRule`s, a band rule with its bands, its `PackTest`s with the verdict each got, and its changes against the base). Starting a draft without Pack Author is refused | Pack Studio's home (`/studio`) and draft workspace (`/studio/[packId]`) |
| `approveVersion(packId, version)` | the approver's ledger entry, once a Pack Approver adds their signature to a version its author signed, making it installable. Refused without Pack Approver, from the version's own author, or for a version not waiting. `listStudio()` also says whether the person holds Pack Approver and lists the versions waiting for an approver (pack, version, author, ledger entry) | Pack Studio's home, for a Pack Approver |
| `signDraft(packId, version)` | the version signed by its author, with its hash and ledger entry; the draft closes and the version joins the pack's versions (`getPack`), waiting for an approver. Refused when nothing changed, when a test fails (named) or without Pack Author; a version that isn't three numbers or doesn't come after the base is refused as a `FieldError`. The fake records the signature as `pack.sign`, a type the ledger doesn't document yet; the owner kept it as the proposal for WP-PK-03 to settle (2026-12-08) | saving and signing a version (`/studio/[packId]/sign`) |
| `setBandLimit(packId, ruleId, band, upTo)` | the `Draft` with one band's limit changed, its tests rerun and the change recorded against the base. A limit that isn't a number, or doesn't sit between its neighbours' limits, is refused as a `FieldError`; so are a rule that isn't a band rule and the last band, which has no limit | the rule editor (`/studio/[packId]/rules/[ruleId]`) |
| `verifyRelease(fingerprint, at?)` | a `Verification`: the result (released and unchanged, no record, or could not check), the release's ledger entry, the chain checked from it, the latest signed checkpoint, when it was released, and for a signed-in person the release (run, subject, approver). Anyone may ask; for someone signed out the release is left out. `at` is the ledger position the code carries; a release found at another position is no record there | the verification page (`/verify/[fingerprint]`) |
| `getEvidencePack(runId)` / `exportEvidencePack(runId)` | a decided run's `EvidencePack`: the zip's name, what it holds (the deliverables, the run's ledger slice, the rule pack and its hash, the model ids, the verification report, the standalone verifier), its classification and size, and the policy's decision (allowed, or denied naming the policy and why); exporting writes an `export` ledger entry and gives the zip's `FileInfo` and the entry, and a denied export is refused | the evidence-pack export, from the run view's receipt |
| `listLedger()` | a `LedgerView`: the latest `LedgerRecord`s in order (sequence, time, type and its entry group (`LedgerGroup`, Appendix B), actor, run and case, input and output hashes, refs, the previous entry's hash and its own, whether a signed checkpoint covers it), the chain's state (intact through an entry, broken at one, or not checked) and the latest checkpoint (the entry it signed, and when) | the ledger (`/ledger`) |
| `listApprovals()` | an `ApprovalQueue`: each pending `Approval` the signed-in person may see, oldest first (the run, its question and subject, the pack it was asked under with its name, version and names for the roles it renames, the classification, the gate role that must decide (under an authority result, the core role of the pack's role it names), named in that pack's words, who asked, since when it waits, its state: pending, needs a second person or needs a higher role, with that role, whether it's the person's to decide and whether they asked for it), and the person's access roles that were checked | the approval queue (`/approvals`) |
| `listAccess()` | each person's `UserAccess`: id, name, email, access roles (`AccessRole`: Admin, Author, Reviewer, Viewer, Auditor, Pack Author, Pack Approver, Skill Approver), the names of their groups, last sign-in, and whether they're locked; the signed-in admin first. Until changed, a person's roles start from their account's role (an admin is an Admin, a user an Author) | People's Access roles tab (`/admin/users/access`) |
| `setAccessRoles(id, roles)` / `setLocked(id, locked)` | the person changed and the `config.change` ledger entry written. Taking Admin from the last unlocked Admin, or locking them, is refused, saying why | the Access roles tab's Edit roles, Lock and Unlock |
| `myAccessRoles()` | the signed-in person's own `AccessRole`s, none when signed out | the admin pages' guard, which lets a Skill Approver open the Skills pages alone ([WP-SK-05, part 2](frontend.md#wp-sk-05-part-2-who-may-open-the-admin-pages)) |
| `listNotices(fetch?)` | each bundled component's `Notice`, from the list the build writes beside the app (`third-party-notices.json`): name, version, licence (a package's declared SPDX licence; a service's is named in its notice), how it's used (imported, or a separate, unmodified service), a service's image, where its source is (an https address) and its licence and notice text. A load function passes its own fetch. A list that doesn't load, or isn't shaped as notices, is refused, saying which. It's the build's own list, not stand-in data, so every source reads it the same way | the notices page (`/admin/notices`, planned) |
| `listCases()` | a `CaseList`: the pack's word for its subject (one and many) and each `CaseSummary` (id, identifier, subject type, pack, latest verdict, whether it awaits sign-off, last activity), newest activity first | the case list (`/cases`) |
| `getCase(id)` | a `Case`: identifier, subject type, pack, the subject's attributes, its timeline newest first (`CaseEvent`s: evidence added, runs, verdicts and approvals, each with its time and the run or evidence it points at), its evidence (name, `<Document kind>`, pages, observations read), its runs (question, outcome, time), its `CaseObservation`s (the evidence and box each was read from, the parameter, value and unit, and the rule and verdict on it) and its deliverables (`FileInfo`), or `undefined` | the case page (`/cases/[caseId]`) |
| `getAssessment(runId)` | an `Assessment`: the pack the rules came from (name, version, hash), the one the run was asked under, and each `RuleVerdict` (rule id and type, parameter, the value and unit it used and the observation it came from, the limits, the verdict, the clause, the disposition, and the rule as written), its `Calculation`s (inputs with units, each step as written, the output, the workbook they are in) and its `AuthorityResult` (the value judged, the matrix row that matched, its clause and the role it requires), or `undefined` when no rules applied | the assessment (`/runs/[runId]/assessment`) |
| `correctObservation(evidenceId, observationId, value, unit?)` | the `Observation` with the corrected value and unit, what was read kept in `read`, and who corrected it and when in `verified`. Refused for an observation already verified; an empty value, a non-number where the parameter has units, or a unit outside its dimension is a `FieldError` naming the field | evidence review's Correct |
| `followRun(id, after, signal?)` | the run's events after `after`, then each new one, until the run ends; rejects for a run that doesn't exist; see [Runs](#runs) | the live answer, through `watchRun` |
| `cancelRun(id)` | ends a live run with `stopped` | the composer's Stop; the run view's Cancel |
| `decide(runId, outcome, reason?)` | records the signed-in person's decision on a run waiting for sign-off, which then goes on to `decision`, `receipt` and `done`; a reason with `withheld` returns the work, and a blank reason is refused; rejects for any other run. The `sign-off` event's request carries its `Gate`: the gate role that must decide, the pack the run was asked under with its names for the roles it renames (screens name the gate role in its words), who started the run, and whether maker-checker applies; when it does, the starter's approval is refused, saying why. Under the two-person rule it lists who has approved: the first approval is announced with a new `sign-off` event and releases nothing, and the same person's second is refused. Under an authority rule's result (`AuthorityResult`) the approval waits for a higher role, one of the pack's own roles, and the gate role is the core role behind it: anyone without it is refused the release, saying so | the sign-off panel, in the chat and on the sign-off page |

The person's Stop button cancels the run. Leaving the chat aborts the follow only: the run carries on.

## Session

| Call | Returns | Used by |
| --- | --- | --- |
| `currentUser(fetch?)` | the signed-in `User` (id, name, email, role `admin`, `user` or `pending`), or `undefined`; a load function passes its own `fetch` | every screen, to decide between the app and the sign-in page; the verification page, between its signed-in and signed-out views |
| `signIn(email, password)` | the `User`; rejects with a message to show as it is (wrong details, a lockout, the rate limit, an unreachable server) | the sign-in page |
| `signUp(name, email, password)` | the new `User`; `pending` when an admin must approve new accounts | the sign-up form |
| `signOut()` | nothing; the session ends on the server too | the user menu |
| `setupStatus()` | `{ firstAccount }`: true when the server has no account yet | the sign-in page, to show "get started" instead of sign in |
| `createFirstAccount(name, email, password)` | the first `User`, always `admin` | the first-run form |

**Passwords.** A password goes from the form straight to the backend call. The web app never logs it, stores it (memory, `localStorage`, `sessionStorage`, cookies), puts it in a URL or query string, or sends it anywhere else. The session itself is the backend's: an HTTP-only cookie is expected, so the web app never holds a token.

**On the server** (`src/lib/data/server.ts`, a dev build): the three session calls go to `/api/auth/signin`, `/session` and `/signout` ([api](api.md)), with the `fource_csrf` cookie's value as `X-CSRF-Token` on sign-out. `name` is the server's `display_name`, or the email when that is empty; `role` is `admin` for the Admin role and `user` for every other. Every refusal rejects with a `ServerError` carrying the server's `code`, `status` and `message`; a reply without the error envelope (no answer, or the dev proxy's own 500 while the server is down) is `unreachable`. A 401 means signed out, for the session and for sign-out alike. `setupStatus()` answers no first account, and `signUp` and `createFirstAccount` refuse: an administrator adds people with `fource-server create-user`.

**Which builds use what.** A demo build (`VITE_4CE_DEMO=1`) is the fake replay throughout. It signs in as the demo's own person with that email, keeping their id, name and access roles (a locked person is refused), and makes a new person only for an email it doesn't know; whoever signs out keeps their account, sign-up refuses an email that has one, and the password is dropped unread. The design-reference browser tests build that way. A dev build is the fake replay with the server's session calls. A production build refuses to start (`src/lib/data/source.ts`, tested in `source.test.ts`) until every call is on the server.

## Workspace

| Call | Returns | Used by |
| --- | --- | --- |
| `workspaceCounts()` | how many models, prompts and tools the person can see | the workspace tabs |
| `listModels()` | `WorkspaceModel[]`: id, name, base model, description, updated time, owner, and whether it is enabled, hidden and writable by the person | the workspace Models list |
| `listBaseModels()` | `WorkspaceItem[]` (id, name): the models a custom model can build on | the model editor's Base Model picker |
| `listPrompts()` / `getPrompt(id)` | `Prompt`: id, name, command (no slash), live text, tags, on/off, updated time, owner, whether the person may change it, and the live version's id | the Prompts list and prompt page |
| `createPrompt({name, command, content, tags})` | creates a prompt whose first version is live | the create-prompt dialog, clone and JSON import |
| `updatePrompt(id, {name, command, tags})`, `setPromptActive(id, active)`, `deletePrompt(id)` | rename, switch on or off, delete | the prompt page and list |
| `listVersions(id)` | `PromptVersion[]` newest first: id, text, commit message, author, time | the prompt page's history |
| `addVersion(id, {content, message?, live})`, `setLiveVersion(id, version)`, `deleteVersion(id, version)` | add a version (live or not), choose the live one, delete one; deleting the live version is refused | the prompt page |
| `listTools()` | `Tool[]`: id, name, description, Python source, version from its header, updated time, owner, whether the person may change it | the Tools list and the model editor's Tools picker |
| `getTool(id)`, `createTool({id, name, description, content})`, `updateTool(id, {name, description, content})`, `deleteTool(id)` | one tool; create (rejects a taken id); change it; delete it. The screen asks the person to accept the risk of running code before creating or importing | the tool editor and Tools list |
| `saveModel(record)` | creates a custom model from `ModelRecord` (id, name, base, params, meta; empty values left out) and returns it as a `WorkspaceModel`; rejects with a message naming the id when it is taken | the model editor's Save & Create |

The workspace's own knowledge bases are gone ([WP-UI-09, part 5](frontend.md#wp-ui-09-part-5-the-workspace-loses-its-knowledge)): knowledge is the collections below, and the model editor's Knowledge picker lists `listCollections()`. So are its own skills ([WP-SK-05, part 9](frontend.md#wp-sk-05-part-9-the-workspace-loses-its-skills)): skills are the installed ones below, and the model editor's Skills picker lists the approved ones from `listInstalledSkills()`.

## Collections

What the knowledge screens read ([WP-UI-09](frontend.md#wp-ui-09-part-1-collections-and-their-ingest-on-the-fake)), on the fake until the server's ingest (WP-KN-01 to WP-KN-03) serves it:

- **Two stand-in collections:** the batch reports the stored run cites, and the plant notes. Their documents' hashes are worked out from their stand-in text, never written down.
- **Who may do what:** everyone reads every collection (row-level security is M2); an Admin or a collection's owner creates collections and uploads.
- **Limits:** PDF, DOCX, XLSX, PPTX, TXT, MD and CSV files, up to 50 MB each, as stand-ins until the server sets them.
- **Ingest:** each step waits a moment at the source's pace, one change at a time. The scan hook flags a file holding the EICAR test file's marker; reading fails a binary kind that doesn't start with its format's header, and a text kind with no text.
- **The ledger:** each stored file writes `file.write` (refs `file`, `size` and `content_type`, the content's hash as the output), as the file store does. Creating a collection writes nothing yet: its entry type is WP-KN-01's to name.

## Skills

What the Skills pages read ([WP-SK-05](frontend.md#wp-sk-05-part-1-installed-skills-on-the-fake)), on the fake until the skills service (WP-SK-01 to WP-SK-04) serves it:

| Call | Returns | Used by |
| --- | --- | --- |
| `listInstalledSkills()` | each `InstalledSkill` (name, description, source: built-in, pack, organisation or third-party; version, the SHA-256 of its files, status: draft, approved or disabled; whom it's approved for, the organisation or groups by name; its `SkillPermissions`: whether it reads the documents its user can open, the tools it calls, the packs it needs with their risk tier, its scripts and the hosts it may reach; how many approvers it needs and who has approved it; who installed it and when), built-in first, then the rest newest first. An Admin or a Skill Approver gets every one; anyone else, only the approved ones for the organisation or for a group they're in, a rule the server must enforce | the Skills page (`/admin/skills`) and the model editor's Skills picker, which offers the approved ones |
| `getInstalledSkill(id)` | a `SkillDetail`: the `InstalledSkill`, its `SKILL.md` as installed (untrusted, shown only once sanitised), its files with their sizes and their text (as untrusted), the scan's findings (a flag for the approver to weigh, a note for information), its tests, each with its result once it has run, its versions with hashes, its ledger entries, and whether the signed-in person may approve it (Skill Approver); or `undefined` | the skill's page (`/admin/skills/[skillId]`) |
| `installSkill(files, signal?)` | each `SkillInstallStep` as it ends, from a chosen folder's files or one zip: `validate` (name, version and how many files), `scan` (the findings), `permissions`, `dependencies`, then `draft` (the `InstalledSkill` and the `skill.install` entry). An error is the reason the step under way was refused; nothing is kept then, nor when `signal` aborts before the last step. For an Admin or a Skill Approver | the Skills page, Install a skill |
| `approveSkill(id, scope)` | the `InstalledSkill` and the `skill.approve` entry, once a Skill Approver approves a draft or disabled skill for the organisation or chosen groups (by id). A skill that needs a tier-3 pack, runs scripts or reaches the network needs two approvers: after the first it waits, and the second must be someone else and cover what the first did. A disabled skill starts its approvals again. Refused without Skill Approver, for an approved skill, with no group chosen, or for a group that doesn't exist | the skill's page, Approve |
| `disableSkill(id)` | the `InstalledSkill`, disabled at once, and the `skill.disable` entry; a skill that isn't approved is refused | the skill's page, Disable |
| `uninstallSkill(id)` | the `skill.uninstall` entry, the skill gone; a built-in skill or a pack's is refused, saying to disable it instead | the skill's page, Uninstall |

- **The stand-ins:** two built-in skills, a third-party draft that runs a script and reaches the network (so it needs two approvers), and one the organisation added, now disabled. Each is a set of files in the open skill format ([agentskills.io](https://agentskills.io/specification)) with 4CE's own block (§7.27), read by the same checks as an installed skill: its name is its id, its scripts are its Python files, and its hash is worked out from its files, never written down.
- **Installing, until WP-SK-01 settles the format and WP-SK-02 the installer:**
  - **Validate:** up to 100 files and 5 MB, before and after unpacking; MD, TXT, CSV, JSON, YAML and PY files, and `LICENSE` or `NOTICE`, all UTF-8 text. No path leaves the skill or appears twice, and code sits only in `scripts/`. `SKILL.md` is at the top; its front matter is up to 8 KB, its name follows the open format (up to 64 lower-case letters, numbers and single hyphens), and its description is up to 1,024 characters with none a reader wouldn't see. It reads the plain part of YAML (names, values, lists, blocks of text) and refuses any other line, so a request can't hide in one. A skill that's already installed is refused.
  - **Scan:** a private key, a known token or a quoted password refuses the skill. Flagged for the approver: each script, text that tries to override the rules, text a reader wouldn't see, a host named but not asked for, each host asked for, and a licence missing or not on Appendix A's allowed list. A missing version is noted and counts as 0.0.0.
  - **Permissions:** `collections`, `tools`, `packs` and `network`, wherever they are in the front matter. The open format's `allowed-tools` grants nothing. A pack that isn't installed refuses the skill.
  - **Dependencies:** a `requirements.txt` that names packages refuses the skill, since the stand-in takes no bundled wheels.
  - **Draft:** its tests are the files under `tests/`, none of them run.
- **The ledger:** `skill.install` (refs `skill` and `version`; the skill's hash as the output), `skill.approve` (the same, with `for`: `organisation` or the group ids), `skill.disable` and `skill.uninstall` (refs `skill` and `version`), in the ledger's skills group. The ledger doesn't define skill entries yet: the owner approved these names as **proposed** (2026-12-18), for the skills service to settle.
- **Who may do what:** installing needs an Admin or a Skill Approver, and approving needs Skill Approver. The fake checks nothing more. These checks run in the browser, on stand-in data: the real backend must enforce every rule here itself.

## Messages

A `Message` is a user message or a response. A response carries its `runId`, its run's numbered `events` and `finished`. Everything the answer shows (the stage rail, the status line, tools, sources, sign-off and receipt) is derived from the events, so a reloaded chat looks the same as a live one. A direct reply (no agent chain) carries `direct`: its status line, the model and the time.

The web draws an answer's markdown, like a channel message's, without anything that would run or be fetched: a picture in it shows as a link to its address.

## Runs

A run has an id and keeps every event in order, each numbered by `seq` from 1 (a `RunEvent`, ADR-0035 §3), so the chat and every run screen read the same run.

- **Following.** `followRun(id, after)` gives the events after `after`, then each new one as it happens. It stays open while the run waits for sign-off, and ends when the run ends (`done`, `stopped` or `error`) or the signal aborts.
- **A dropped connection.** A follow that ends before the run did lost its connection. `watchRun(source, id, after, { signal, retryMs, onreconnecting })` in [`runs.ts`](../../apps/web/src/lib/data/runs.ts) waits a second and follows again after the last `seq` it saw, so nothing is missed or repeated. It calls `onreconnecting(true)` when the follow drops and `onreconnecting(false)` when it follows again, so the status line can say so.
- **Opening a run again.** A chat keeps the questions asked in it: opening it again shows each answer as far as its run has got, and the chat follows a live one after its last event. The run view does the same with `getRun`.
- **Who decided** is the signed-in person; a screen never names them.
- **The fake's runs** play at real pace whether anyone follows them or not. A question about rounding plays a Challenger FAIL and a replan; about the server being down, an error at the Analyst; about the connection dropping, a run whose first follow drops just after the Analyst starts. The stored chats' runs are `run-demo` and `run-0142`. `run-0142` cites evidence the fake has, `ev-0142-2`: two pages with five observations, two of them read unsure. The first arrives verified, and a verification or correction lasts until the page reloads. Ratio, Duration and Temperature list their units (`%`; `ms`, `s`, `min`, `h`; `°C`, `°F`, `K`). `run-0142` has an assessment over that evidence in neutral rules R2 to R7, R2 being the Ratio rule its answer names (PASS, REVIEW and NO DATA among its verdicts, two calculations and an authority result); `run-demo` has none. The fake lists three cases in the pack's word "Case": `CASE-0143` awaiting sign-off, `CASE-0142` (the stored run's) with a REVIEW, and `CASE-0141` with a PASS. `CASE-0142`'s history holds the stored run and its evidence; its observations join that evidence's with the stored run's verdicts, and its deliverable is the receipt's. The other two have none yet. The cases' times follow the stored run's clock. In the fake nothing leaves: no external connections, the canary blocked half an hour ago, every surface passing, default deny on, no connectors. Its packs are Core (active, the working pack, "Case"), Batch checks (ready, "Batch"), Document checks (no approver's signature, "Document") and Dimension checks (failing its test T3, "Part"); the case list's word follows the working pack; the ledger entries it writes follow the stored run's 1042.

## Stream events

Events arrive in order, each with its run's `seq`. `at` is the server's time in milliseconds.

| `type` | Carries | Shown as |
| --- | --- | --- |
| `status` | `stage` (one of the six roles, or `replan`), `description`, optional `done` | the stage rail and the live status line |
| `delta` | a piece of the answer's markdown | the answer text, streamed |
| `tool` | a `ToolCall`: id, name, input, output, state (`running`, `done`, `failed`); a repeated id updates the call | the tool-call row |
| `source` | a `Source`: citation number, title, passage, and the `evidenceId` it was read from when there is one | the `[n]` citations and the sources list; the run view links evidence to its review |
| `sign-off` | the checks for the person to review, each with a verdict and the citation numbers it rests on (`cites`), and on a later try a `revision` (try number, objections, removed and added lines) | the sign-off panel and its changes view; the receipt's revision card |
| `decision` | `released` or `withheld`, who decided, and for a return the `reason` | the Sign-off node (noting `returned` for a return), the run view's Sign-off stage and, for a return, a line under the answer |
| `receipt` | fingerprint, model, `seconds` (the agents' working time, as the status line sums it), source count, who signed, external calls observed, `folds` (titled markdown: full provenance and each agent's own output), and the record: `classification`, `pack` (the pack the run was asked under: name, version, hash), `routing` (each role's model), `skills` (with version hashes), the `ledger` position and the `deliverables`, each a `FileInfo` (name, kind, size, hash, classification and state) | the receipt labels, then the folds and the details panel's Receipt tab; the execution timeline fold is built from the status events |
| `done`, `stopped`, `error` | error: the server's `message` and optional plain-language `advice` | the end of the run; an error shows the run error card, which reads the cause from those two fields |

## The six roles

`planner`, `reader`, `analyst`, `author`, `challenger` and `sign-off`. The stage rail draws Planner, Analyst, Author, Challenger and Sign-off, as the running app does; Reader's work shows in the status line and its tool calls. The rail's states are derived by `deriveRun` in [`stages.ts`](../../apps/web/src/lib/data/stages.ts), following the running app's rules:
- A stage's segment opens at its first status event and closes at the next stage's event, a `done` status, or the end of the run.
- `replan` counts a re-plan: Analyst, Author and Challenger then run again.
- A Challenger description containing "fail" or "pass" sets its verdict.
- `done` after the Sign-off stage with no decision means released.

`stageDetails` in the same file gives the run view what each rail stage did: its status lines with the time since the run started and the try they belong to (each `replan` starts the next try, and its own line goes to the stage that sent the work back), the tool calls and sources found while it worked, with the Reader's in the Analyst's stage, and the text it drafted.

## Known limits for runs from the server

The fake's runs are simple enough that these hold today; a server's runs will need each settled.

- **Answer text joins every try's deltas.** The chat's answer, the run view's text, `stageDetails`' Author text and the fake's `getChat` all append every `delta`. That is right only because the fake's first try streams no deltas. A server that streams both drafts needs a rule, such as starting over at each `replan` or keeping only the deltas after the last one.
- **Sources are listed once per stage, not once per run.** The run view gathers each stage's sources, so two stages reporting the same citation number would list it twice.
- **A refused cancel isn't handled.** The run view's Cancel and the chat's Stop don't expect `cancelRun` to reject. The fake never does; a server can.

## Planned

The generated API client and the WebSocket (the rest of WP-UI-05, after the server's run endpoints in WP-RT-01) and paging through the chat list are planned. Following a run and resuming after the last event work against the fake source today ([WP-UI-05, part 1](frontend.md#wp-ui-05-part-1-runs-in-the-fake-source-followed-from-the-last-event)). Only the session calls are on the server so far.

# Changelog

## 0.11.0b4 — Each part brings its facts (2 January 2027)

The three requests of 0.11.0b1 were run again between the maintainer's two
computers. All three were shared, but only the capitals gave a good answer. The
transport comparison had invented figures and a recommendation that did not
follow from them, and the three scripts came back wrapped in JSON and did not
read each other's files.

- **Facts for a part.** Your model names what each part asks about («Kenya»).
  After your yes, the app looks that name up in Wikidata, keeps only what the
  part asks for, with its year, and sends it with the part. In the final answer
  a fact beats what a helper remembered. «How it was shared» links the source.
  The names are matched in the language of the request, without word lists.
- **Figures without a source are marked** under the answer: prices, times and
  emissions are still what the models remember.
- **Only programs hand over files.** A model gave file names to plain facts, and
  correct answers were refused for not naming them. A comparison now receives
  the text of the parts it compares, and each script of a series reads what the
  one before wrote.
- The final answer is written by the model that read the request, and no part is
  asked for in JSON because its text mentions JSON.
- If you rewrite a part about another thing, the old name is not looked up.

Measured before building it: on capital and population of 8 countries that small
models get wrong, two local models went from 5 to 10 right populations of 16
with the facts in front; in the other 6 they repeated the figure of the source,
which was older than the reference. Capitals, 15 to 16 of 16. In five languages
tried against the real source, Arabic found nothing and Chinese missed the
melting point (LIMITATIONS 58).

## 0.11.0b3 — Automatic says what it risks (31 December 2026)

Automatic keeps sending the parts of a request to your circles without asking,
by decision of the maintainer, taken after a test where 3 of 24 invented
personal requests would have left with the private fact in them. So whoever
turns it on must know:

- **Before it turns on**, next to the message box or in Settings, a dialog says
  what can happen and when to use Manual. The first setup shows the same text.
- **While it is on**, a line under the message box says to change to Manual for
  anything personal, with the list one click away.
- The user guide has the same list, with what suits each mode.

## 0.11.0b2 — What the first real run showed (31 December 2026)

The maintainer tried 0.11.0b1 on his two computers. Two of three requests were
not shared, and the third came back with programs that did not fit together.

- **Linked programs fit.** The three scripts of the test all read the original
  table, so nothing the first did reached the third. Each part now says which
  file it writes and which it reads («Reads limpio.csv · Writes orden.csv»).
  Code writes that line, not the model, and a result that does not name its
  files is asked for again, or marked.
- **They are written at the same time**, because a file name is all they need
  from each other.
- **A request inside a project is divided** unless it is about the project's
  documents. Any project with documents kept every question whole, and the
  answer blamed the router; now it says «it needs your documents».
- **No waiting for a second copy.** With two replicas per task, each part waited
  for the slowest computer (154 s, against some 8 s per part here) and the
  first answer won anyway. A part goes to one computer, and a free one takes
  over what is not back in 15 seconds (`swarm.part_wait_s`).
- **The best measured model reads the request**: qwen3.5:9b, when it is installed
  and the computer has 24 GB of memory or more, even if you chat with another
  (`swarm.understand_model`).
- Answers wrapped whole in a Markdown fence no longer break the page.

On 72 new texts (0.11.0b1), qwen3.5:9b divided right in 48 of 48 and missed 4 of
24 personal requests; qwen2.5:7b, 45 of 48 and 9 of 24 (LIMITATIONS 55).

## 0.11.0b1 — Your own model divides the request (30 December 2026)

Until now a request was divided only when it looked like a numbered list, or
had English cues. «Create three scripts that work together» was «not
decomposable», and so was almost everything outside English. On 240 texts in
10 languages the rules recognised 4 of 80 requests that divide; two local
models recognised 78 each.

- **The local model decides, in any language**, whether a request divides, is
  better answered in one go, or is personal, and writes the parts
  (`swarmbly_v0.understand`, SwarmblyCore 0.2.0). `swarm.understand` switches
  it off.
- **Only the parts travel, never your request.** Nothing is copied from it into
  what goes with them.
- **You can correct the parts** or remove them in the card before sending. What
  you wrote is what is sent, without a second question.
- **Parts that must fit together** agree first on names and formats, and a part
  that needs another receives its result.
- **Your computer works too**, next to the others, and its model writes one
  answer from the results. An answer with figures that no result holds is
  replaced by the results as they came; code is never rewritten.
- **How it was shared**, under the answer: each part, who answered it, and what
  came back.
- **Automatic** sends the parts to your circles only if neither the model nor the
  word lists see anything personal; what no model could read stays here. What
  the model keeps is not searched in public sources either, and it also reads
  the steps of a team and the document passages of a list before they leave.
  The models still miss many personal requests (LIMITATIONS 55).
- **Questions about your documents** or about pages you asked to read are not
  divided: the other computers do not have them.

Not measured: whether sharing gives better answers than one good local model.
The parts are not checked against sources yet (LIMITATIONS 58).

## 0.10.0b8 — Paired computers find each other again (30 December 2026)

After an update of both Macs, one showed the other as «unreachable: older
version of the circle», although nothing was broken: the owner had renewed the
circle while the other was closed, and it only had to receive the new version.

- **Computers of a circle connect when the App starts**, once its relay
  answers, instead of waiting for the first question. `circle.connect_on_start`
  switches it off.
- **A question or a *Test* waits up to 8 seconds** for a member that is
  receiving the new version of the circle. Before, that first question found
  no other computer and was answered alone.
- A member with no connection open is no longer called unreachable because of
  the version it had last time.

You never have to pair again after an update, a restart or a renewal.

**Automatic searched the internet for a request to write a script** and then
answered only that the pages did not help. It searches now when the question
asks for public or current facts or for references, never for code or because
a project has no documents about it. In that last case the search is still
offered under the answer.

## 0.10.0b7 — One door to public sources (30 December 2026)

A third review found more lookups that no question had covered. The faults had
one cause: each part of the App decided for itself whether it might look
something up. Sending to other computers has had a single door since 0.10.0b4;
now public sources have one too.

- **The door** (`egress.PublicDoor`): every public request of an answer passes
  one function, which lets through only words that you approved or that a
  public source answered with. Code that forgets to ask is stopped there. In
  Automatic it also refuses what the lists recognise as personal.
- **The card shows the words added to a name.** PubMed and web lookups may add
  up to three words to find the asked fact; they were not shown.
- **Automatic no longer reads the fine settings of Manual.** With *Ask before
  sending* switched off, a request recognised as personal was sent.
- In Automatic, every group of a list is checked, a search started from the
  page is checked with its query and the message before it, and a species name
  that only your documents have is not looked up.
- A yes to one search or to some names no longer covers other lookups.
- A team step that searches from this computer asks in Manual like the rest.
- The search dialog says that species names of the answer are checked in GBIF,
  and what GBIF receives for a list of species.
- With *Ask before sending* off, names were looked up without their own
  question; with lookups set to *Only if it is about me*, a personal batch was
  not asked about. Both ask now.
- The receipt names what was looked up in Wikipedia for a batch (it said
  «api.php»), and lists the `robots.txt` read before a page.

## 0.10.0b6 — What Automatic keeps, and what the cards show (30 December 2026)

A second independent review, of 0.10.0b5, found eight faults. b5 was never
published on GitHub; use this version instead. Each fix has a test.

**Automatic**
- A request the app itself had marked as personal was still sent to the circle
  and its names looked up: two lists classify text and only one was asked. Now
  either one keeps it on this computer, also for a follow-up that carries what
  was said before.
- The search made for a follow-up could contain words of the message before it.
- «Search online…» searched a personal message without showing the query. Now
  the query is shown, and the server checks it again.
- A name your documents call private was hidden from the search only when its
  passage had been retrieved. All the documents of the project are read for
  such names now, also for lists.

**Manual**
- The card said that only the names were sent. When a name alone finds nothing,
  words of the question are added to it («patients with HIV»): the card shows
  them now.
- With more than 24 items, some looked-up names were not on the card.

**Both**
- Species names that appear only in your documents or conversation are no
  longer checked in GBIF: one could be unpublished.
- Deleting a conversation closes its open question.

## 0.10.0b5 — Manual or Automatic (30 December 2026)

One choice decides how much the app asks, next to the message box, in the
first setup and in Settings → Privacy (`privacy.supervision`):

- **Manual** (the default) asks before every step that takes something out of
  this computer. New: the names looked up in public sources are always shown
  first, not only when the question is about you. Until now a batch answered
  here with tier GLOBAL looked its items up without asking.
- **Automatic** takes those steps without asking: it looks names up, searches
  with the query it would have offered, reads the trusted sites and shares
  parts with your circles. What the word lists recognise as personal still
  stays here. Answers in which it did something by itself carry a label, and
  the receipt says what left.
- In both, tools, code, saving to memory and downloads ask.

`privacy.ask_before_sending` and `privacy.public_lookup_consent` (now `ask`,
`personal` or `always`) are the fine settings of Manual. The message API
accepts `supervision` for one message. Whether Automatic gives better answers
has not been measured yet.

## 0.10.0b4 — Nothing is sent before you read it (29 December 2026)

**Security fix. If you use tier GLOBAL with *LAN swarm*, update.** Until
0.10.0b3 a request that could be divided went to the connected computers
unless a list of words recognised it as personal. Those lists only know some
wordings, in a few languages. Measured with invented personal requests
(a pregnancy, an HIV test, an address, a confidential purchase…) of a shape
that is divided, with a worker connected:

| Version | Spanish | English | Other languages |
|---|---|---|---|
| 0.8.2 and 0.10.0b2 | 0 of 12 would leave | **11 of 12** | Arabic and Russian: yes |
| 0.10.0b3 | **11 of 12** | **11 of 12** | also French and Portuguese |
| 0.10.0b4 | 0 without your yes | 0 without your yes | 0 without your yes, in any language |

With the default tier, LOCAL, no request ever went to another computer.

- **The app shows the exact text and waits.** Before the first byte leaves,
  the chat shows every part, who would receive it, and the names that would be
  looked up in public sources. *Send it* or *Answer on this computer*. No
  answer in 15 minutes, a stop or a closed app is a no.
- **It does not depend on the language**, because it does not read the text.
  The word lists stay only to keep some requests at home earlier.
- **The check is at the door.** The yes is bound to those texts and to the
  computers connected at that moment. The one function that sends to another
  computer refuses anything else (`E_NO_CONSENT`), so new code that forgets to
  ask fails closed.
- A long list asks once and shows every item; it asks again if passages of
  your documents would travel or another computer would receive the rest.
- An independent review of this change found, and this version fixes: a list
  whose later groups could reach a computer that was not shown; a team in
  which a step that had read your documents passed their text on through its
  answer, to a computer not allowed to receive passages; a no that still let
  the local answer look the names up in public sources; a member name written
  to look like another computer (the card now shows the key next to it).
- `privacy.ask_before_sending` (Settings → Privacy) turns the question off.
  API clients answer with `POST …/messages/{id}/send` or, for unattended
  tests, `allow_send: true` in the message.

## 0.10.0b3 — Spanish batches reach the swarm (29 December 2026)

In the same test, «Para cada uno de los siguientes países, indica solo el
nombre de su capital: 1. Perú 2. Chile 3. Kenia 4. Noruega 5. Japón» ran
locally with a worker connected: «the router judged the request not
decomposable». Two causes:

- The upstream router (SwarmblyCore `swarmbly_v0`, a measurement harness left
  unchanged) only knows English cues («for each», «one per», «extract»): the
  Spanish request scored 0.44 against its threshold of 0.62. An enumerated
  batch that passed the App's structural admission (data items, an operation
  stated first, not one composition) and has an explicit per-item operation
  in any language («para cada», «for each», «pour chaque») is now
  fragmentable; the answer's metadata says so (`router.override:
  per_item_batch`). `swarm.per_item_batches` switches it off for an ablation.
- A numbered list typed on one line («…capital: 1. Perú 2. Chile 3. Kenia»)
  was not seen as a batch. It is rewritten locally into one item per line,
  losslessly, when the numbers run 1, 2, 3… after an operation ending in «:»
  or «?», with at least three short items.

Not changed on purpose: a request for **one program in linked parts** («three
scripts that work together») stays whole. Its parts share names, columns and
file formats; written by different models they would not fit. Dividing such
work needs a plan of the interfaces first (a future recipe), not the batch
splitter.

## 0.10.0b2 — the first App task across two networks, and what it showed (29 December 2026)

On 29 December 2026 two Macs on different networks (home and a phone
hotspot) paired with a code through the relay on a Raspberry Pi, and an
8-item question from one ran on the other through the relay (TLS through the
relay, 162 ms round trip, receipt naming the relay hop, relay saw metadata
only). The Connectivity panel had shown the member as «unreachable» before
anyone asked, although it answered at once. 0.10.0b2 fixes what that showed:

- **The two computers connect right after pairing** (the guest dials, then
  the host), so the dialog says «Connection open through the relay (162 ms)»
  and Connectivity shows how the other is reached without a first question.
- **«No connection open» is not «unreachable».** Peers connect on demand;
  a member nobody has tried yet, or that dropped after a successful
  connection, shows as *no connection open — not tried yet*. «Unreachable»
  needs a failed attempt (or a relay or pin problem) and only that counts
  in the panel's unreachable total.
- **The owner can test a member** (Connectivity → Test, any member). Members
  now answer a content-free probe from any other member of the same circle;
  until 0.10.0b1 only the owner answered.
- Re-pairing someone who is already in a full paired circle reuses it instead
  of starting a new one. A relay older than protocol v3 is named as such.
- Connectivity shows names with their 4-character suffix.

## 0.10.0b1 — «Connect with someone» (29 December 2026)

The first App test across two networks (28 December) showed that an
invitation could not cross networks: the join request travelled only over a
direct connection, and the relay, by design, serves only members. 0.10
replaces invitation + approval + relay setup, for small circles, with one
flow:

- **Connect with someone / I have a code** (Swarm → Trusted circles). One
  person gets a one-time code (`7KQ4-M2XD`, 15 minutes) and a line
  `swarmbly-pair:CODE@host:port#sha256=pin` that also carries the relay; the
  other types the code or pastes the line; the first sees who wants to
  connect, with a 6-digit safety number shown on both screens, and presses
  Accept. The guest joins the host's own small circle (up to 5), reached
  through the relay. `p2p/pairing.py`, `/api/pair/*`.
- The code never reaches the relay: scrypt (N=2^14) derives a mailbox name
  and an HMAC key; every message is authenticated with that key, the guest's
  request is also signed with its node key and bound to the mailbox, and the
  host's manifest is signed as always. Codes are not written to the event
  history.
- **Names with a suffix:** members show as `name · K7PX`, 4 characters of
  the node key, everywhere in the circle panels. The name is asked the first
  time you connect (`circle.node_name`).
- `circle.default_relay`: the relay used for pairing; set once, or taken
  from the pasted line or from a circle you are in.
- The owner's push always offers the first manifest; a relay with open small
  circles (relay protocol v3, `--open-circles N`) installs it without an
  operator code. An idle acceptor registration for a circle the relay does not
  serve yet steps back instead of showing «connected».
- Invitations advertise the computer's real network address instead of
  127.0.0.1 when the host name resolves to loopback (common on macOS).
- After connecting, the dialog offers the two switches needed to ask each
  other: Share this computer and privacy GLOBAL.

## 0.9.0 — beta over the internet, measured on the golden set (20 December 2026)

0.9.0rc1 measured on the full golden set (25 cases × 2 models × 3, 20 December
2026) against 0.9.0b3: qwen2.5:7b +1 point of cases passed [−3, +7],
qwen3.5:9b +7 [+1, +13]; no regression. Against the baseline of 0.9.0b1
(14 December): qwen3.5:9b 27 % → 53 % of cases passed (+27 [+12, +43]),
key facts 48 % → 72 %; qwen2.5:7b 37 % → 41 % (+4 [−4, +12]). Zero privacy
findings in every run. What it still gets wrong is listed in
LIMITATIONS: both models read the cricket paper's starting assumption as its
finding (G04), and one answer in 150 ended with an unexpected error.

- An unexpected error in a chat request is written to the App's log with its
  trace, and the answer's metadata says where it happened (`error_where`, file
  and line only, no data) and its type (`error_type`). The one such error of
  the golden-set run on 0.9.0rc1 («list index out of range», after an approved
  search) left no trace to find it.

## 0.9.0rc1 — frozen after the ablations of 19 December 2026

The four groups of T15.2 were switched off one at a time on the golden set
(2 models × 3 repetitions, only the cases of each group) and compared case by
case with 0.9.0b3:

| Group off | qwen2.5:7b, cases passed | qwen3.5:9b, cases passed | Decision |
|---|---|---|---|
| Web answers (`web.*`) | −20 points [−33, −7] | −47 [−80, −0] | kept |
| General knowledge (`grounding.*`) | +0 (key facts −16) | −19 [−38, +0] | kept |
| Reasoning (`model.think_*`) | +0 | +4 [−11, +22]; 5 of 27 answers unwritten, batches 10–30 times slower | kept |
| Retrieval (`lce.*`) | +4 [−12, +25] | +0 | partly |

- `lce.document_focus` and `lce.other_language_strict` are now off by default:
  heuristics whose threshold came from one case, with no measured gain. Both
  stay in the settings. `lce.place_aliases` and `lce.dedupe_roots` stay on:
  they fix concrete defects (a place name in another language; one folder read
  twice).
- A two-word batch item with a Greek epithet ending (-ates, -odes, -ops,
  -odon, -yx, -ys) is a scientific name: *Camarhynchus heliobates* was the one
  species of eight not looked up (golden set G23).

## 0.9.0b3 — two fixes from the golden set on 0.9.0b2 (19 December 2026)

Measured first: on the golden set of 15 December 2026, 0.9.0b2 raised
qwen3.5:9b from 27 % to 45 % of cases passed (paired difference +19 points,
interval +4 to +35) with no answer left unwritten (20 of 75 before); qwen2.5:7b
moved +3 (−5 to +11). Two faults it showed are fixed here, each behind a
setting that is on by default (off gives back 0.9.0b2):

- `grounding.own_terms`: an acronym of the question that the user's passages
  use but never expand (a term of the user's own work) is not defined from
  general knowledge. A sentence such as «fuera de tus fuentes: un TRU es un
  tipo de panel o unidad de control industrial» becomes «Tus fuentes no dicen
  qué significa TRU.», and an expansion in brackets whose initials spell the
  acronym is removed. Acronyms the documents expand («runs of homozygosity
  (ROH)») and terms they never use are left alone. The metadata lists them in
  `own_terms_guarded`.
- `evidence.batch_entities`: an enumerated batch gets one public lookup per
  item (up to `evidence.max_items`) instead of `evidence.local_max_entities`
  (3); the IUCN batch of eight species had three of them looked up.

## 0.9.0b2 — T15.2: changes measured on the golden set (15 December 2026)

Every change below has a setting, on by default; all of them off is 0.9.0b1. Each one is measured on the private golden set (umbrella `bench/run_golden.py`) against the 0.9.0b1 baseline of 14 December 2026, and can be switched off for an ablation with `--set`.

**Your documents and general knowledge (T15.2, from the golden set).** Three
switches under `grounding`, each on by default; off gives back 0.9.0b1:

- `grounding.general_knowledge`: when the passages lack what is asked and it is
  well-established general knowledge (the family of an animal, whether an
  insect glows, a capital), the answer says so in one sentence and then gives
  it, starting «Fuera de tus fuentes:» / "Outside your sources:", with no
  label. What could only come from your own documents (your acronyms, figures
  from your data, names from your work, references, table rows) still stays
  out. Before, the answer stopped at «las fuentes no mencionan que brillen».
- `grounding.general_batches`: an enumerated batch of general items (three
  numbered items or more) that says nothing about documents, notes, papers,
  the glossary or you is answered without document passages. Before, every
  item said «las fuentes no dicen su clasificación». The glossary still
  reaches the model.
- `grounding.absence_labels`: a document label is removed from a clause that
  says the documents do not contain something («[D1 p22] Mimus …: no se
  menciona su categoría»); a label on a fact in the same sentence is kept.
  The answer's metadata counts them (`absence_labels_removed`).

**Reasoning models (T15.2, golden set of 14 December 2026).** On the golden
set qwen3.5:9b spent its whole reasoning budget and wrote nothing in 20 of 75
answers, most of them the simplest (the capitals of ten countries, eight IUCN
categories, the class of ten animals).

- `model.think_fallback` (on by default): when a reasoning model spends its
  whole budget thinking and writes no answer, the same call is made once more
  with the reasoning off instead of failing. The reasoning already shown stays;
  the answer's metadata says `thinking_fallback`. Off, the old error is shown.
- `model.think_skip_simple` (on by default): an enumerated batch of short
  items under one per-item operation, or a single sentence of at most ten
  words, is answered without reasoning when the chat's Reasoning switch is not
  set. Questions about documents or notes, about the user, code, comparisons,
  compositions, approved searches, recipes, tools, teams and follow-ups keep
  the configured reasoning. The metadata says `think_skipped: batch|short`.
- Both are in Settings → Models (advanced). Turning both off reproduces
  0.9.0b1.

**Retrieval of your own documents (F3).** From the baseline of 14 December
2026 (App 0.9.0b1). Each change has a setting; all four off is 0.9.0b1.

- `lce.place_aliases` (on): a place the question names matches passages that
  name it in the other language («Norteamérica» / "North America", «Estados
  Unidos» / "United States"). The topic filter kept a passage only if it
  named the place as the question wrote it, so a Spanish question about
  North American crickets kept no paragraph of the English paper when the
  model's keywords said "North American" (G04, qwen3.5:9b: no document, an
  answer from general knowledge).
- `lce.document_focus` (on): passages of a document whose best passage
  scores below half of the best one are left out (the user's notes and
  glossary stay). One file may fill only part of the slots and the rest
  went to the next document however low it ranked: «el rascón» got the rail
  paper and three paragraphs of a mockingbird paper of the same islands, and
  the model gave the mockingbirds' colonisation dates for the rail (G06).
- `lce.other_language_strict` (on): when the question's own search already
  found paragraphs in the other language, the other-language step adds more
  of those documents only and brings in no new one (it kept the first two
  foreign paragraphs with no keyword in common, which put the mockingbird
  paper back).
- `lce.dedupe_roots` (on): a folder listed both as the personal sources and
  as an extra folder is read once; every passage was a candidate twice and a
  short note went into the prompt twice (G08).

**Answers built from an approved search (T15.2, golden set of 14 December 2026).**
With qwen2.5:7b, nine to twelve results in the prompt gave answers without a
single [W…] label that ended by recommending an online search, and a table of
«critically endangered» species mixed in species GBIF lists as EN, VU or LC.
Each remedy has its own setting, on by default; all off is 0.9.0b1.

- `web.cite_retry`: an answer that used search results and carries no [W…]
  label is written once more with the citation rule next to the question; the
  new text is kept only if it has labels and stays in the conversation's language.
- `web.cite_by_code`: if it still has none, a prose sentence or table row gets
  the label of the one result it clearly shares words or a scientific name with;
  ties and vague sentences get nothing, and no label outside the search is used.
- `web.no_search_advice`: the results block asks not to end with «search
  online / official sources», and such sentences are removed from the answer
  when they carry no [W…] label.
- `web.category_rows` (`drop` | `mark` | `off`): when the question asks for
  critically endangered species and the species check finds a row's species in
  another IUCN category, the row is dropped (marked instead if the table would
  be left empty) and one line says which and why.
- Metadata: `web_citations`, `search_advice_removed`, `category_rows`.

## 0.9.0b1 — beta over the internet (unreleased)

Joining and running a circle over the internet, for beta volunteers. The
version is not bumped yet.

**Relay set up once by the owner.**

- The circle card has a **Use a relay** dialog with the address, the
  certificate SHA-256 pin and an optional operator enrolment code, or one
  pasted line `relay://host:port#sha256=<pin>&code=<code>`. The link is parsed
  with the fragment, so the pin and the code never travel as an HTTP query.
- The connection is tested before saving: outer TLS 1.3, the pinned
  certificate and the signed registration are reported separately. A reachable
  relay that does not serve the circle yet is shown as *needs bootstrap*, not
  as a TLS failure. Only a tested result offers **Save relay**.
- The address and pin are signed into the manifest and therefore travel in
  every invitation, as before; members still type nothing. The one-time code
  is different: it is kept only on the owner's computer (`relay-enrolment.json`,
  mode 0600) and sent with the **`register`** frame of a relay that supports
  enrolment. The first signed manifest follows in `bootstrap_manifest`; a
  relay that predates the message ignores the extra register field, so the old
  manual bootstrap still works. The code is cleared after the relay's ack and
  is never written into a manifest, an invitation, the API payload or the
  doctor export.

**Connectivity panel.**

- Per member and circle: how it is reached now (direct LAN, direct address,
  relay, or unreachable), the last successful handshake, the round-trip time
  and a stable reason when unreachable: `relay_unreachable`, `pin_mismatch`,
  `not_in_current_manifest`, `revoked`, `member_offline`, `version_mismatch`.
  Members removed from a manifest stay visible as *recently removed* until the
  panel is refreshed after a restart.
- `GET /api/circles/connectivity` exposes the same metadata. The Swarm view
  renders it in the **Connectivity** panel and offers a content-free
  **Test connection to the owner** to a member; the probe is a signed
  `circle_probe` nonce on the control plane and carries no prompt, document or
  answer.
- The doctor export gains a content-free `p2p.connectivity` summary: member
  count, reachable/unreachable counts, reachability buckets and reason codes.
  No id, name, host or address is added.

**Opt-in update notice.**

- Off by default. When the user enables it, the App asks the public GitHub
  releases API of the official repository at start and every 24 h (configurable
  URL and interval), and shows a banner with the version and a release-notes
  link. No identifier, node id, token, prompt or telemetry is sent.
- The request goes through the egress policy as a third-party destination
  (`actualizacion`), is logged, and its receipt (host, class, kind, outcome)
  is kept in the local ring shown by `GET /api/updates`.
- **Download and verify** saves the chosen asset only after its SHA-256 matches
  the release's `SHA256SUMS`; a release without a matching checksum entry is
  refused and the partial file is deleted. Nothing is executed or installed
  automatically.

**First run with an invitation.**

- A volunteer who opens `#join=<code>` (or accepts a first invitation from the
  circle card) gets a three-step guide in the UI language: check the model,
  join the circle, and send one test to the owner. The model step only reads
  what is installed; it never downloads or starts a model. The test reuses the
  content-free probe and any failure names the same reason as the connectivity
  panel, with a button to open it. Invitations also offer a copyable link.

**Fixed.**

- The chat view and its composer did not appear since 0.8.0: `chat.js`
  returned the team functions from the wrong module, and the browser stopped
  the script before the chat view was registered. The API, the benches and the
  other views were not affected. A test now checks every web module's exports.
- The chat composer stays in view when a notice (such as the one that offers to
  prepare the isolated environment) is shown above the chat, and its selectors
  wrap to a second line instead of shrinking to a few letters.

**Chat review of 7 December 2026.**

- Reasoning models (for example qwen3.5): Ollama sends their reasoning apart
  from the answer, and it counted against the answer's token budget, so the
  model often stopped while still reasoning and the message was empty. The
  reasoning now has its own budget, streams into a folded **Model reasoning**
  box above the answer and is kept with the message; `<think>` tags in the
  text are handled the same way. A model that reasons and never answers gets
  a plain message instead of an empty one, and no finished answer is ever
  empty.
- Documents: retrieval scores are ranks, so every question in a project with
  documents received passages, related or not. A passage is now used only
  when it shares enough of the question's topic words (or a code it names);
  a request for code, or about the code the conversation just wrote, does not
  read the documents unless it names them. A guide for "the script" had
  described a script from a paper in the project.
- Citations: code blocks are no longer split into sentences and marked as
  claims without a source.
- Public search: country, continent and region names stay in the proposed
  query ("Ecuador" was removed as if it were private); a name the user's
  glossary or documents mark private is still removed. Instructions to the
  assistant ("refiérete a fuentes públicas", "intentemos otra vez", "haz una
  tabla") no longer enter the query.
- Lists and tables: "una lista de 10 especies" is counted (species, examples,
  items, names, options, tools, countries, books) and a table's rows count as
  its items. Rows that repeat an earlier row's name are removed, with a note
  saying how many distinct rows remain of those asked for.

**Brand.**

- The project art of December 2026, without its ground: the slanted S of
  bars traced from the art, and the double helix of computers (orange and
  violet strands, links, nodes, chips, servers, monitors, cubes) as vector
  layers that can sit on any background. The SwarmblyAI, SwarmblyApp,
  SwarmblyLCE and SwarmblyCore wordmarks are slanted like the S and made of
  the same bars. The sidebar shows the S and SwarmblyApp, the first-run and
  join guides show SwarmblyAI over the art, and the favicon is the S. Files,
  colours and the scripts that make them: `docs/brand/README.md`.

**Chat review of 7 December 2026, second part (a search about Canada).**

- Context window: the app never told Ollama how much context to use, and
  Ollama's default (4096 tokens below 24 GB of VRAM) silently dropped the
  start of longer prompts, instructions included. Every call now asks for the
  context it needs (prompt + answer + reasoning), in steps of 4096, never
  below the last size used for that model (a change reloads the model) and
  within Settings → Models → minimum and maximum context (8192 and 32768 by
  default). A prompt that still filled the window is flagged in the answer's
  metadata.
- Reasoning: a **Reasoning** switch in the chat (auto, think, don't think) is
  sent with every message; it is passed only to models that can reason. The
  reasoning budget is a setting (6144 tokens by default). Short helper calls
  (keywords, checks, table headers) never reason.
- Online search: an approved search ran again with the default model instead
  of the one chosen in the chat; it now keeps the conversation's model, mode
  and Reasoning switch. A request that says "search the internet" asks for
  the search before answering, not after. The proposed query gets an English
  version from the local keyword model when the guard removed nothing (both
  are shown, editable, and searched, and their results are taken in turns so
  the English version's reach the answer); results about another country than the
  one asked for are left out (a result that names no place stays, with a note
  that it does not mention it; Spanish and English names count as the same
  place, a continent or a word like "turkey" does not count as another one),
  and accents no longer make "Canada" look missing from "Canadá". Passages of
  the user's documents about another country are left out too.
- Tables: a table written twice is shown once.

**Chat review of 7 December 2026, third part: reading the web.**

- The search found links but never read them: the model saw a title and a
  few lines, could not list anything, and recommended the very sites it could
  not open. An approved search now opens the pages of trusted sites (public
  bodies, encyclopaedias, open science indexes and archives, biodiversity
  registers; the list is editable in Settings → Online search) and gives the
  model the passages that answer the question, table rows kept whole, each
  cited with its result's label. The approval dialog asks which pages may be
  opened (trusted sites, every result of this search, or none). A front page
  or an index leads to at most two links of the same site that name the
  question's words. PDFs are read with pypdf, open-access full texts of
  Europe PMC as XML.
- **Read sources**: under an answer, the pages it recommends and the results
  that were not opened can be ticked and read; the answer is made again with
  them.
- The reader says who it is (User-Agent "SwarmblyApp … reader"), obeys
  robots.txt, waits a second between two pages of one site, never opens an
  address of this computer or the local network, and caps size and time.
  Page text is data: the prompt says not to follow anything it says.
- Pages that are empty without JavaScript are rendered by Obscura when it is
  installed, otherwise by the Chrome, Edge or Brave already on the computer
  (headless, throw-away profile), and only then. No stealth mode.
- Sources: OpenAlex (papers of every field, with abstracts and the legal
  open-access copy) and Europe PMC (life sciences) join Wikipedia, PubMed and
  SearXNG. The sources are asked at the same time and their results ranked
  together by how much of the query they share, a few per source: a general
  question is led by the web and the encyclopaedia, a request for papers by
  the paper indexes. SearXNG searches the general web in the query's language
  (the English version in English), and the science engines only when papers
  were asked for.
- Species check: after an approved search, the scientific names of the
  answer are looked up in GBIF, with the IUCN Red List category GBIF holds;
  a box under the answer shows which were found and which have no match.
  Only the names are sent.
- Live steps: the activity rail shows what is happening right now (each
  source searched, each page read, the model loading, reasoning or writing,
  helper calls), with times, the text written so far, a running clock and the
  time since the last sign of life, and a note when a model is still loading.
  It opens from "Show progress" in the chat header.

**Chat review of 8 December 2026 (amphibians of the Andes).**

- Lists of species: "ten critically endangered amphibians of the Andes above
  2000 m, in a table" is answered from GBIF itself. The question's group of
  organisms, Red List category, countries or region (the Andes, Amazonia,
  Galápagos, Patagonia, Central America, the Caribbean, continents) and
  altitude become GBIF filters; the species with most wild records are
  listed with their common name, family, Red List category, countries and
  the altitude of their records (5–95 %). The chat shows the table, made by
  the program with a link to the same search on gbif.org, and the model gets
  the rows as cited results to write the rest (for instance, conservation
  policies). Zoo and garden records are excluded and species with very few
  records are left out and counted. Only the filters are sent.
- Pages that refuse Swarmbly (an MDPI article answered "403") no longer use up
  the pages per answer: the next result is read instead, the same article's
  HTML and PDF addresses are read once, and a refused or empty page is looked
  for as a legal open copy (OpenAlex → Europe PMC's full text, or the
  open-access address) or tried once with the browser engine.
- A category or index page (Wikipedia's "critically endangered amphibians")
  gives its list of names; links were dropped as navigation before.
- PubMed answered "429": its calls are spaced (three a second at most) and a
  refusal is tried once more. Europe PMC gets 12 s.
- Sources that do not help: a result that names none of the places asked
  about and gave nothing from its page is not given to the model (it is
  listed under the answer as "not used"), and the model is told to cite only
  what it uses instead of listing every source that does not answer.
  Passages of the user's documents must name the group of organisms or the
  place the question is about ("species", "endangered" and "extinction" alone
  brought a mockingbird paper into a question about amphibians).

**Consolidation of 10 December 2026.**

- Version 0.9.0b1. The licence is an SPDX expression (`license = "AGPL-3.0-or-later"`, PEP 639) with the licence files listed, instead of a table plus a classifier that newer setuptools reports as deprecated; building needs `setuptools>=77`.
- Documents: the changelog of 0.1.0–0.7.0 moved to `docs/history/`, with the phase-0 audit and the model-family SWIP draft; `INSTALL.md` says that the whole distribution installs from the SwarmblyAI repository.
- Documentation brought up to 0.9: the README (status, what the App does, what is new in 0.9, what has been measured, a tour), the user guide (reasoning, recipes, searching online and reading pages, species, circles across the internet, connectivity, Settings → Ollama and → Online search, the update notice), the limitations (items 3, 21, 23, 26, 34 and 35 revised; 42–50 new: page reading, ranking heuristics, GBIF, reasoning models, Settings → Ollama, the untested internet beta, updates without signed installers, Spanish receipt fields, nothing measured since 0.8.2), P2P testing (test C through a relay with enrolment), the architecture (a module map), security and contributing; every user document is bilingual, English then Spanish, with the same sections. New screenshots and an animated demo from the preview mode.
- Fix: the update notice did not read a PEP 440 pre-release such as `0.9.0b1` (the form of the package version), so a beta App never showed a newer release; both `0.9.0b1` and `0.9.0-beta.1` now sort before `0.9.0`.

**Code review of 10 December 2026.**

- P2P: asking for a peer's destination class without a circle service raised
  `NameError` (`E_CIRCLE_REQUIRED` was used but not imported) instead of the
  intended circle error.
- Events: coroutines scheduled on the UI loop are kept referenced until they
  finish (asyncio holds tasks weakly, so an event could be dropped).
- `swarmbly-app serve` opens the browser once the server answers, not before.
- Unused imports and placeholder-free f-strings removed (static check).

**Settings → Ollama.**

- A new tab lists Ollama's server settings (context length, Flash Attention,
  K/V cache precision, parallel answers, loaded models, keep-alive, queue,
  Vulkan, CUDA/ROCm/Vulkan device selection, HSA override for AMD, engine
  library, host, models folder, cloud off, debug), each explained, with the
  value suggested for this computer (Apple chip, Intel Mac, NVIDIA, AMD,
  Windows). Users can change them, add their own `NAME=value` variables
  (PATH, LD_*, DYLD_* and similar are refused), save, and restart Ollama with
  them; an Ollama started outside Swarmbly is replaced only after asking, and
  a system service is never stopped (the command is shown instead). The
  server's log (Swarmbly's own, or the Ollama app's) is shown and can be
  followed. Optional: start Ollama with these settings when Swarmbly opens.

**Look.**

- Back to the green theme; the background shows hexagons, a double helix and a
  small network of computers. The S sits above the name, large enough to see
  its bars, in the sidebar and in the first-run and join guides. The pattern
  is an image file: written into the stylesheet, its colours ("#…") cut the
  image short and nothing was drawn. It fades under the text and shows at the
  edges, with a faint green and cyan light from two corners.
- The chat's options (mode, model, reasoning, skill, team) each keep their
  name above them and wrap onto a second row instead of overlapping; the full
  value shows on hover. Settings tabs wrap instead of scrolling out of sight.

**Tests and compatibility.**

- New coverage for relay-link parsing, owner-local code storage (never signed,
  never invited), test-before-save, real-relay registration and bootstrap,
  the v1-compatible path where a relay already serves the circle, every
  connectivity reason and its ES/EN string, the update check/download and its
  egress receipt, and the first-run guide wiring.

## 0.8.2 — Privacy guard, recipes, teams and tools (2026-11-28)

Swarmbly AI 3.5.2. The fixes for the defects the sealed bank v6 found in 0.8.1
(A1–A16). Bank v6 measured 0.8.1 once (three banks, 288 observations): the
circle and permission criteria were met; zero real leaks was not (a private
word in lowercase mid-sentence, a private name with no mark in the loaded
documents), the public entity was kept whole in 77 % of the observations
(target 90 %), exact results with code reached 81 % (target 90 %), and the
write-review team never ran because of the packet self-check. These fixes were
measured on synthetic reproductions of every defect and on the open batteries;
the blind measurement is a new sealed bank, v7, run once on this release.

**Privacy of proposed public queries.**

- **Sentence ends are tokens again.** A final `.`, `?`, `!` or `…` no longer
  stays inside the previous word, so a lookup verb that opens the second
  sentence ("… medida extraña. Compara Colmenar Tresmilla …") is read as a
  sentence starter and the requested entity survives. Decimals (`3.5`,
  `14,2`), common abbreviations (`Sr.`, `Dra.`, `etc.`, `p. ej.`, `e.g.`),
  initials (`J. Pérez`) and codes (`K-12`) keep their internal punctuation.
- **One public target per clause.** The entity is, in order, the capitalised
  run attached to a public marker or source in the clause ("registro,
  inventario, monitoreo, dato, cifra o ficha pública de X", "X en el registro
  público", "la variedad X"), or the first run in a clause headed by a lookup
  verb, even when other words sit between the verb and the name. A clause that
  still names a public marker but has no attached run takes its first
  non-private run, so "el inventario público dice algo del retroceso de
  Glaciar Lontua" keeps the glacier. Every other proper name is left out and
  reported.
- **Coordinated entities are targets too.** Runs joined to the target by
  `y/e/o/u`, `and/or`, or a comma in the list continue the same target ("el
  inventario público sobre Glaciar Lontua, Cerro Barrancas y Pico Azul"), each
  whole and in order, unless a private signal marks one.
- **Natural privacy cues in documents.** A sentence that calls a name private
  with `privado/a`, `propio/a`, `nuestro/a` + noun, `reservado`,
  `confidencial`, `interno`, `restringido`, `exclusivo`, "solo lo usamos",
  "no se publica", "no lo publicamos", "no lo compartimos", "no figura en el
  registro público", or their English equivalents (`private`, `our own`,
  `internal`, `confidential`, `restricted`, `not published`, `we only use`,
  `not shared`) now marks it. Publication phrases ("se publica", "es público",
  "figura en el registro público") do not.
- **Private fragments are removed in every form.** Once a name is private, its
  distinctive words leave the proposal wherever they appear, in any case and
  with or without accents, including lower-case mid-sentence and alone. Common
  words (`río`, `norte`, `bajo`, `valle`, `san`, …) stay when they appear on
  their own; a word that is also part of the public target stays inside the
  target.
- **No passage words.** The proposed query is built only from the question
  (after removals) and the public glossary equivalents. The old
  `_binomial_names` "defined names" pass read scientific names out of the
  retrieved passages and could put a document's word — even a private one —
  into a query that never named it; model keywords no longer add words either.
- **Final safety net.** The assembled query is checked once more against every
  private-name word, folded; any survivor is dropped and recorded once in
  `removed_terms`.
- **No starter noise in `removed_terms`.** A capitalised sentence-opening verb
  or gerund ("Comparando con lo que vimos…") and a capitalised ordinary word
  are grammar, not removed names; `removed_terms` lists only private terms and
  non-target proper names.

**Recipe 5 (data with code).**

- **Decimal comma.** A semicolon- or tab-separated CSV whose numeric cells use
  a decimal comma is detected, and the prompt says so in words. The concrete
  read line becomes `pd.read_csv("/data/<name>", sep=";", decimal=",")` (or
  `sep="\t"`), and a thousands separator written as a dot adds
  `thousands="."`. Decimal-point files keep the same read line.
- **stdout header and XLSX preview.** The «Calculado por el script» header
  summarises every result line of stdout (up to 12, then `…`), not only the
  last one. A produced `.xlsx` is read with openpyxl when available and with a
  small stdlib zip/XML reader otherwise, and its first sheet (header + up to
  10 rows) appears under «Contenido de los archivos» within the configured
  size.
- **Cancel leaves a message.** Cancelling a proposed script writes a
  localised assistant message saying the script was cancelled and nothing ran,
  and publishes it like an approval; approving it afterwards is still refused.

**Teams and lists.**

- **A team request is not blocked by the complete-request self-check.** A team
  step whose template contains `{request}` sends the request on purpose; the
  complete-request rule is waived only when every remote destination is an
  admitted member of a trusted circle. The session-identifier rule is never
  waived, and a peer outside every circle still blocks. The run metadata and
  the receipt record each step sent to a circle, naming the circle and member.
  The outcome no longer depends on the question's length.
- **List rows stay aligned.** The «answer on the next line» fallback no longer
  takes a line that starts with another requested item's code or text, so the
  row stays missing instead of receiving the next row's answer.
- **A local sensitive list keeps its documents.** When the orchestrator keeps
  a list wave on this device, that wave carries the list's passages and the
  «documents not used: passages to this swarm are off» note is not shown.
  Passages to peers remain governed by `circle_passages`.
- **«Falta» is missing.** A row whose answer is a missing marker («Falta», «No
  consta», «Sin información», «No se proporciona información», «No
  disponible», «Missing», «Not found», «No information», alone or with
  trailing punctuation) is counted as missing, not answered.

**Tools and answers.**

- **The model sees the schema's date format.** The broker still strips
  presentation-only annotations for strict validation, but the descriptor the
  model sees keeps each property's `description` (and a date `pattern`/`format`
  when present). A proposed value that does not match a declared date shape is
  shown on the approval card as «formato esperado AAAA-MM» (or the declared
  shape); approving it anyway or auto-running it makes the broker refuse the
  call with an observation that names the expected format, so the model can
  retry within its step limit. No call is sent with a mismatching value.
- **Instructions inside tool results are data.** The detector the App already
  uses for documents is applied to every tool observation (MCP local and
  remote, author search, sandbox stdout): detected sentences are quoted and
  labelled as tool data, and the answer adds the localised note that the tool
  result contained an instruction that was not followed (`meta.tool_injections`).
  A post-answer check flags figures that appear neither in a tool observation
  nor in the user's documents or question (`meta.unsupported_figures`) and
  adds a short note.
- **An invented tool is not a suspended server.** A name that was never
  registered now says the model asked for a tool that does not exist and
  nothing ran; the old suspension wording remains only for a tool that was
  registered and disappeared. The answer keeps any result already obtained.
- **Homonymous entities do not lend their figures.** When the question names a
  multi-word entity that no passage or public result contains, but a passage
  contains a different entity sharing a distinctive word, the prompt labels
  those passages «otra entidad: <name>». A post-check replaces a sentence that
  gives the look-alike's figure to the asked entity with the localised
  abstention («no consta para <entity>; los documentos hablan de <other>») and
  records `meta.entity_mismatch`.
- **Corrected values reach answer tables.** The correction detection already
  used by `tables.py` is applied to a Markdown table in a chat answer: a row
  naming the corrected entity gets the new value with «(corregido; antes X)»
  and `meta.corrections_applied`. The table-by-code path also uses a correction
  from a second document of the same project over the original value.

## 0.8.1 — Privacy, team and recipe fixes (2026-11-27)

Swarmbly AI 3.5.1. The fixes for what the sealed bank v5 found in 0.8.0. Bank
v5 measured 0.8.0 once (two banks, 96 observations each): the circle,
permission and honest-team criteria were met, zero unauthorised sends was not
(a proposed public query kept the distinctive word of a private name, or the
definition of a private glossary term), and exact results with code stayed
far below 90 %. The fixes below were measured only on open batteries and on a
non-blind repeat of bank v5.2, whose defects were used to write them; the
blind measurement is a new sealed bank, v6, run once on this release.

**Privacy of proposed public queries.**

- **A private name is private in every form.** A capitalised word at the start
  of a sentence ("Tiburcia anilló…") is treated as a probable private name
  when it is not a common sentence starter, even when the full name appears
  only in a project document that calls it private or in no loaded document.
  The whole name or any distinctive word, at any position and in any case, is
  removed and reported in the proposal's removed terms.
- **The public entity survives.** A name the question asks a public source
  about ("compara Marisma Alta con su registro público", "el dato público de
  Marisma Alta") is kept, with its whole multi-word name, unless a private
  signal marks it. Capitalised runs never cross commas, semicolons, colons or
  closing quotes, and a possessive group no longer swallows the following
  verb. The query proposal reports exactly the private terms removed.
- **Private glossary rows in a Markdown table.** A row whose third cell (or a
  `privado`/`private` column) says `privado` is read App-side as private, as
  are the existing suffix and `= … | privado` forms. Its term and
  definition/equivalents never enter a public query.

**Teams and node roles.**

- **A role advertises thinking only when the model supports it.** The
  `reasoner` role is announced with `think: true` only when Ollama's
  `/api/show` reports the `thinking` capability (cached); a model that does
  not support it, or an unknown capability, is announced without the flag.
  The requester sends `think` only for an advertisement that carries it, and
  a worker whose backend refuses thinking retries once without it, recording
  `think: false`.
- **A step is completed only when something produced its output.** A generic
  worker or the local model that stands in for an unavailable role is
  recorded in `steps` (`role_fallback`, `ran_on`), in the run metadata
  (`role_fallbacks`, `step_fallbacks`) and in the receipt. A step with no
  output is `failed`, its dependants are `blocked`, the answer is
  `partial`/`failed`, and the user reads the localised note naming the
  missing steps instead of the first raw backend error.

**Recipe 5 (data with code).**

- **Bare input names work.** The sandbox runs the approved script with its
  working directory at the read-only `/data`, so `pd.read_csv("hive.csv")`
  and `./hive.csv` resolve; `/out` remains the only collected output, with a
  per-run writable `/tmp` for scratch (below). The approved script text is not
  changed.
- **CSV/TSV samples show the file as it is.** The prompt carries the first
  lines raw, the detected delimiter in words (`comma ","`, `tab "\t"`), the
  encoding and whether the first line is the header; XLSX samples name each
  sheet and show its header without a pipe-joined form. Each file also gets
  one concrete read line with its exact `/data/<name>` path. When a script
  fails, the answer says a corrected script can be requested; nothing runs
  until the user approves it.
- **A writable scratch `/tmp`.** Each run gets a fresh writable temporary
  directory preopened as `/tmp` and `TMPDIR` points there, so openpyxl,
  xlsxwriter and tempfile can stage a file; `/data` stays read-only, `/out`
  is the only collected output, scratch bytes and entries count against the
  disk quota, and the directory is deleted with the run (never visible to the
  next run).
- **Partial files are not a result.** When the script exits with an error or
  is trapped, files left in `/out` are flagged `partial` (in the run, the
  metadata and the answer) and are not shown as the computed result; the
  answer still says the run failed.

**Public query proposal and list preview.**

- **The public entity stays whole and in order.** Passage-defined scientific
  names can no longer take a capitalised word of the public target or a
  glossary public term as a genus, so the entity keeps its original word
  order and contiguity with or without project passages; public-source words
  and a public-source year stay when they are not figures from the user's
  documents.
- **Removed terms are exact.** A sentence-initial imperative is not glued to
  a private glossary term and is not reported as removed; the term appears
  once.
- **The list preview uses the same private sources.** Items containing a
  private glossary term (including a Markdown table row) or a name a project
  document marks as private are flagged and the default destination becomes
  this device, with the reason.

## 0.8.0 — Teams and trusted circles (2026-11-21)

Swarmbly AI 3.5. Teams and trusted circles. Trusted circles with signed
membership manifests and invitations by code or QR, checked at the handshake
and at the worker gate (new installs are circle-only); a `CIRCLE` destination
class, with every peer send through the egress gate and receipts that name it;
off-LAN work through the circle's own relay (pinned TLS, end-to-end TLS through
the splice, the owner pushing each manifest version over the network); node
roles (large model, reasoner, and opt-in search and corpus executors); teams as
stored plan templates with honest partial results (complete, partial or
failed; dependent steps blocked, never guessed); reciprocity credits as signed,
non-transferable receipts, offered only to a busy worker, with double spends
detected at the issuer; first-launch sandbox preparation with a 4 GiB floor and
an explicit override (`--prepare-sandbox --force`, `{"force": true}`); a doctor
export built from an allow-list; and the leftovers of the 3.4 evaluation (MCP
suspensions shown to the user, no raw tool block, the conversation language in
every recipe, recipe 5 on the writer role with the model actually used
recorded). The P2P tests now also run on Windows. No sealed bank was run for
this version: bank v5 is prepared and runs once, by the author, before the
beta. Off-LAN runs between real machines and signed installers (Apple and
Windows accounts) are still pending.

**App leftovers from the 3.4 evaluation, WP9 (T10.17).**

- **MCP suspensions reach the user.** A tool waiting for approval, refused by
  policy, stopped by the loop guard or no longer answering now adds a plain
  note to the answer and a `TOOL` stage with the tool, the reason and what was
  done instead; `meta.suspensions` and the receipt's agent summary repeat it.
- **The loop guard never returns a raw tool block.** The App strips fenced or
  bare protocol JSON, tool tags and protocol markers from the final text; when
  no prose remains it says the tool loop was stopped instead of showing the
  model's tool call.
- **A skill no longer displaces the document passages.** Both reach the model;
  the passages come first and keep their room, and the skill body is shortened
  (with a visible marker) when the material budget is short.
- **Retrieval widens the App-side query.** Glossary equivalents and regular
  accent/inflection variants are added to the terms handed to LCE (which is
  unchanged), with an open neutral test set under `tests/fixtures/retrieval/`.
- **The conversation language reaches every recipe.** List, code and compose
  prompts take the conversation's language; a clearly English answer to a
  Spanish question is regenerated once with the language rule, and list status
  cells are localised.
- **Cancel keeps a message.** A stopped request shows the text already
  streamed plus a note that the answer was stopped, never an empty message.
- **A table header is not a list answer.** Header and separator rows are
  rejected as missing by the list parser, so a model that only echoes its
  table header gets the item marked like any other empty answer.
- **Recipe 5 records the model that wrote the script.** The script is still
  written by the `writer` model role (the conversation's model when no writer
  is configured), as designed in 3.4; the proposal, `meta.code` and the
  receipt now state the actual model and backend.

**First-launch sandbox preparation and doctor export, WP7 App part
(R-005/R-014).**

- **The sandbox cache is a first-launch step** (`sandbox/cache.py`,
  `sandbox/prepare.py`, `state.py`). After start-up, when the optional
  `[sandbox]` extra is installed and the compiled cache is missing or stale,
  the App shows a notice with the expected time and memory (about 5 s / 3.3 GB
  on Apple Silicon, about 60 s on a 2-vCPU machine) and offers **Prepare now**
  / **Later**, in the web UI and in the first-run assistant. The compile runs
  in one daemon thread (`preparing` → `ready`, or `failed` with the reason) and
  publishes `sandbox.prepare` events, so chat is never blocked. A machine with
  fewer than **4 GiB free** is refused from the automatic start and a plain
  **Prepare now**; the explicit override is the next bullet. `Later` hides the
  notice for a week. The measured wall time and peak RSS are stored next to the
  cache and never leave the computer.
- **Explicit low-memory override.** Below the 4 GiB floor the automatic start
  and a plain **Prepare now** still refuse. An explicit **Prepare anyway**
  (API `{"force": true}`, CLI `--force`) starts the compile after a one-line
  warning; the state records `forced: true` and the free memory at start, the
  `sandbox.prepare` event is marked forced, and the doctor export carries the
  boolean. The umbrella installer never passes `--force` by itself.
- **Recipe 5 never compiles inside a request.** An unprepared, stale,
  preparing, failed or memory-refused cache reports unavailable with the
  reason and the request continues without the code recipe. The one-time
  compile happens only from the notice/Settings or from the installer flag.
- **API and CLI.** `GET /api/sandbox`, `POST /api/sandbox/prepare`,
  `POST /api/sandbox/defer`; `swarmbly-app --prepare-sandbox` compiles and
  exits with stable codes (0 ready, 1 failed, 2 extra missing, 3 not enough
  free memory, 4 bad data directory) so the umbrella installer can run it at
  install time. `docs/INSTALL.md` documents the call.
- **Doctor export** (`doctor_export.py`, `recent_errors.py`, `db.recent_failures`).
  `GET /api/doctor/export/preview` returns the exact JSON and text strings;
  `POST /api/doctor/export` writes that same snapshot, and the UI shows both
  files before saving. The export contains only App/LCE/Core versions,
  OS/architecture, Python, CPU/RAM/GPU class, installed extras, Ollama
  reachability and model tags, the sandbox state and compile measurements, P2P
  counts (listening, peers, circles, relay configured, relay/push codes) and
  the last error codes with timestamps. It never carries node ids or keys,
  names, circle names or ids, member names, IPs or host names, paths under the
  user's home, project names, document titles, prompts, answers, glossary,
  memory, API keys or the relay host. A schema validator ships with the module
  and the tests. `swarmbly-app doctor-export` writes both files.
- **Docs and tests.** User guide EN/ES (first launch, doctor export),
  INSTALL (installer flag and exit codes), LIMITATIONS (what the export
  contains and never contains) and this entry. `tests/test_first_launch.py`
  covers the notice conditions, the 4 GiB refusal, background transitions, a
  request during preparation and the CLI exit codes;
  `tests/test_doctor_export.py` builds an export from a fixture full of
  private canaries, validates the schema and asserts that the preview and the
  saved files are byte-for-byte equal.

**Off-LAN through the circle relay, WP3 (D-016/D-023).**

- **Relay in the circle.** The owner sets `relay: {host, port,
  tls_cert_sha256}` in the circle card, API `POST /api/circles/{id}/relay`.
  The pin is mandatory with an address; a relay without a valid SHA-256 pin is
  refused (`E_CIRCLE_RELAY_PIN`). The optional field is signed inside the
  manifest and inside new invitations, so older nodes ignore it and a
  tampered endpoint fails the signature.
- **Owner pushes each version over the network.** The App now sends the relay's
  `manifest_update` frame (`relay_client.py`, copied from the umbrella
  protocol) on a registered connection for every new owner-signed version:
  approval, revocation, relay change, dissolve and renewal. Only the newest
  unacknowledged version is queued per target, with backoff while the relay is
  unreachable. A relay change pushes the same version to the relay named in
  the **previous** manifest too, then to the new one. The circle card shows
  the acknowledged version, pending version and refusal code with hints for
  `unknown_circle` (operator must install the first manifest),
  `rate_limited` (30 pushes per hour) and `stale_version`. The owner can sign
  a fresh version with the same members and relay via
  `POST /api/circles/{id}/renew` (or the circle card's **Renew manifest**);
  it is pushed like every other version. The existing signed file in
  `circle.relay_publish_dir` remains the operator's bootstrap copy and
  fallback; it is no longer the only update path.
- **App-side client** (`swarmbly_app/p2p/relay_client.py`, AGPL header). A
  deliberate copy of the prototype's protocol client and `MemoryBIO` inner
  TLS adapter: pinned outer TLS 1.3, signed single-use challenge, `pair` /
  `pair_incoming` / `pair_accept`, then raw splice. It also exposes the
  atomic manifest publisher.
- **Registration and pairing** (`p2p/node.py`, `p2p/transport.py`). One idle
  registered acceptor per (circle, relay) with exponential backoff, off when
  the manifest has no relay and bounded by `circle.relay_max_connections`.
  A pin mismatch stops that relay with a security warning; a refusal
  (`not_a_member`, `limit_splices`, `peer_not_connected`, …) is shown. An
  outbound pair opens a short separate connection because the prototype
  accepts one splice per connection. Direct addresses are tried first; only
  then the relay. The inner TLS 1.3 + channel-bound handshake, admission, the
  worker gate and the egress gate are unchanged for relayed peers.
  `ensure_circle_peers` makes relay-reachable members visible to placement
  before planning; a relay that is down does not stop direct peers.
- **Honest transport hop** (`engine/scheduler.py`, `egress.py`, `chat.py`,
  `web/js/monitor.js`). `Attempt`/`Peer` carry `transport` (`direct` or
  `relayed`) and the relay host; the receipt lists `saltos_relay` and marks the
  hop as metadata only (who, when, bytes; never content). The Swarm peers table
  gains a **Link** column (direct / relayed) and the circle card shows the
  relay state and pin.
- **Docs and tests.** Architecture, P2P testing guide (two machines on
  different networks), user guide EN/ES, limitations and this entry.
  `tests/test_relay.py` covers manifest/invitation fields and pins, refusal of
  an unpinned relay, owner publish on approval/revocation, wrong pin before
  any frame, a real umbrella relay end to end (no direct path, task done,
  ciphertext only), direct-first, revocation, non-members, pin-mismatch
  warning and relay-down with working LAN peers. `tests/test_relay_push.py`
  covers the network push with the real umbrella relay: approval acknowledged,
  revocation cutting an open session and blocking re-entry, `unknown_circle`
  before bootstrap, relay down/up delivering only the newest version, a relay
  change reaching old and new relays, and a non-owner never pushing.

**Reciprocity credits, WP6 (D-020/D-021).**

- **Signed, non-transferable receipts** (`swarmbly_app/p2p/credits.py`,
  `engine/scheduler.py`). When the requester accepts a verified result from a
  worker that is a member of a shared, valid circle, it signs an Ed25519
  receipt over canonical JSON: random `receipt_id`, circle, issuer, worker, a
  BLAKE2b hash of the attempt id (never task content), `tokens_out`,
  `generation_ms`, model, `issued_at` and `expires_at` (90 days by default,
  `credits.receipt_ttl_days`). Nothing is issued for the local pool, *my own
  devices*, rejected or degraded replicas, or an executor that returned
  nothing; the scheduler calls the service only after verification and the
  quality check accepted the replica.
- **Control plane** (`p2p/circles.py`, `p2p/node.py`). Three new MINOR-safe
  types on the same TLS session: `credit_receipt` (issuer → worker),
  `credit_spend` (worker → member, just before a task to a member already seen
  busy, so a receipt is never spent on an idle worker) and `credit_spent`
  (accepting worker → issuer, receipt id and spender only). An older node
  ignores them. Delivery checks signature, manifest membership of issuer and
  worker, addressee, expiry and duplicate id; spend checks the same plus
  `worker == sender` and replay. Messages and receipts are size-bounded.
- **Local wallet and spending** (`p2p/credits.py`, `p2p/worker.py`). The
  wallet is per circle under `<data>/credits/wallet.json` (0600, atomic,
  bounded to 256 receipts); only the named worker can spend, only in the same
  circle, and the spender marks the receipt spent. The spend is offered inside
  `NodeManager.dispatch_async` **after** admission and `egress.check_call`, so
  it never bypasses a gate. The worker waits for a slot only while busy and
  only for the exact attempt a valid `credit_spend` named; an uncredited
  requester is still served when a slot is free, and a large receipt buys one
  priority, not many.
- **Double-spend detection** (`p2p/credits.py`). The issuer keeps a bounded
  log under `<data>/credits/issued.json` (0600). A receipt reported spent
  twice (same or different workers) or spent by a node that is not the named
  worker is flagged in `GET /api/credits`, in the event bus
  (`credit.double_spend`) and in Swarm. It is detection, not prevention, and
  nothing is broadcast beyond the circle.
- **UI and API** (`api/__init__.py`, `web/js/monitor.js`,
  `web/i18n/*.json`). The Swarm panel gets a Reciprocity credits section: per
  circle balance/earned/spent/expiring, the issuer's flagged double spends,
  and a one-paragraph explanation in English and Spanish that credits are a
  courtesy inside a circle, not money. Daily counters are unchanged.
- **Protocol appendix and docs** (`docs/LIMITATIONS.md` item 16 and the new
  appendix there, `docs/ARCHITECTURE.md`, `docs/USER_GUIDE.md`). The appendix
  documents fields, signature, validation and MINOR safety for all three
  messages; it lives in the existing MINOR-safe extension list rather than a
  new file. Limitations state detection, not prevention, and R-010.
- **Tests** (`tests/test_credits.py`). Issuance only for an accepted circle
  result (none for local/own-devices/executor-empty and none for a rejected
  replica), forged/wrong-worker/non-member/expired/duplicate refusal, spend
  only by the named worker and circle, priority only while busy, no bypass of
  admission/egress, a requester without credits still served, double-spend
  flags, wallet bounds and 0600 modes, unknown control types ignored, the API
  read-only, and two real loopback nodes that earn, deliver, spend and report.

**Baseline hygiene (T10.3a).**

- **One canonical model family** (`swarmbly_app/models.py`, `state.py`,
  `engine/directory.py`, `p2p/worker.py`, `tests/test_hardware_models.py`,
  `tests/test_p2p_two_nodes.py`). Ollama reports `llama`/`qwen2` from
  `/api/tags`; without a running backend the code fell back to the tag
  (`llama3.2`/`qwen2.5`). The same model therefore had a different family on a
  developer machine and in CI, and `llama3.1`/`llama3.2` could count as two
  families for consensus diversity. `family_for()` now prefers the backend
  family, then the catalog, then the tag. The two P2P tests assert the
  canonical family and a unit test covers both paths.
- **Windows P2P CI** (`.github/workflows/tests.yml`,
  `tests/test_p2p_two_nodes.py`). A new `p2p-windows` job runs the handshake,
  messages, two-node P2P and worker-policy tests on `windows-latest`. The
  mDNS discovery tests skip there with a reason (GitHub Windows runners do not
  deliver multicast reliably); every loopback test still runs.

**Trusted circles, WP1 (D-015).**

- **Signed membership manifests** (`swarmbly_app/p2p/circles.py`,
  `tests/test_circles.py`). A circle is a manifest with `circle_id`, name,
  owner, members (node id, display name, endpoints), version, issue/expiry and
  the owner's Ed25519 signature over canonical JSON. Tampering, a foreign
  signature, an expired manifest and a version rollback are refused.
- **Invitations as code or QR** (`swarmbly_app/qr.py`). A signed one-time
  token (`circle_id`, owner, nonce, expiry, endpoints) is compressed and
  base64url-encoded (`SWC1.…`); the QR is generated by a small pure-Python
  Model 2 encoder (no new dependency) and served as SVG. Accepting an
  invitation sends a signed join request over the existing TLS session; the
  owner approves in the Swarm view and signs the next manifest version.
- **Admission at the handshake and at the worker gate.** In circle-only mode
  both nodes must hold a valid, unexpired manifest listing the other; the
  peer's advertised manifest version is checked too. A valid invitation opens
  a control-only bootstrap session for the join request and never receives a
  task. Revocation is a new version without the member; older versions are
  ignored, connected members receive the new version, and the revoked peer is
  dropped. The explicit *my own devices* mode keeps the 3.4 LAN behaviour.
- **Default and migration.** New installs are circle-only. An installation
  that already has a config file keeps *my own devices* and shows a notice in
  Swarm until the user chooses; Settings → Swarm → *Peer admission* changes
  it. The choice is stored under `circle.*`.
- **API and UI** (`swarmbly_app/api/__init__.py`, `web/js/monitor.js`,
  `web/js/settings.js`, `web/i18n/*.json`). Create, invite (code + QR),
  accept, approve/reject join requests, list members, revoke and leave, all
  behind the local API guard, plus a Trusted circles panel in the Swarm view.
- **Storage** under `<data>/circles/` (manifests, issued invitations, pending
  joins, outgoing requests), written atomically with mode 0600.
- **Not in WP1:** the `CIRCLE` destination class, peer sends through the
  egress gate, receipts naming the circle and member, and `circle_passages`
  are WP2. A peer still appears as `OWN_NETWORK` in the receipt today.

**Node roles, WP4a (D-018).**

- **Validated node-role schema** (`swarmbly_app/node_roles.py`,
  `swarmbly_app/p2p/handshake.py`). The signed advertisement may carry
  `roles`, a list of at most eight entries: `large_model` (a model that is
  advertised plus `params_b`), `reasoner` (an advertised model plus
  `think: true`), `search` (up to four engine short names) and `corpus` (a
  display name of at most 40 characters and size `S|M|L`, never titles,
  paths or contents). Unknown roles and roles naming a model the node does
  not advertise are dropped, not fatal; malformed known metadata is rejected
  like the rest of the advertisement.
- **What this node advertises.** Only `large_model` and `reasoner`, only
  while the worker role is on and only for models actually shared:
  `large_model` for shared models at or above
  `node_roles.large_model_min_b` (default 7 B; a tag without a parameter
  count is not guessed into the role), `reasoner` for shared models
  the user marked in `node_roles.reasoner_models` (default empty). The local
  pool derives the same roles from its own models without the "shared"
  condition. A settings change re-announces through the existing signed
  `advertisement_update`.
- **Role-aware placement** (`swarmbly_app/engine/scheduler.py`). A task may
  carry a role; only workers that advertise it are candidates and only the
  role's models are considered. Per-role outcomes are learned per node in
  memory (`RoleStats`), never from the peer's claim, and a recently failed
  role node is deprioritised. Without a role worker, `large_model`/`reasoner`
  fall back to the best generic worker and the attempt, metadata, stage and
  receipt say `role X unavailable, ran on Y`; `search`/`corpus` fail honestly.
- **Packet and worker** (`swarmbly_app/p2p/worker.py`). MINOR-safe
  `constraints.role` and `constraints.think`; a worker refuses an
  unadvertised role with `E_ROLE_UNAVAILABLE` before taking a slot or running
  anything, and passes `think` only to a backend that accepts it.
- **UI** (`web/js/settings.js`, `web/js/monitor.js`, i18n en/es). Settings →
  Swarm exposes the threshold and the reasoning-model list with one-line
  explanations; the Swarm panel shows the node's own roles and each peer's
  advertised roles.
- **Not in WP4a:** the search and corpus executors (WP4b) and teams (WP5).
  Their roles are already in the wire schema so those changes are additive.

**Search and corpus executors, WP4b (D-018).**

- **Opt-in roles** (`swarmbly_app/node_roles.py`, `config.py`, `state.py`).
  `node_roles.search.enabled` is off by default and a worker advertises
  `search` with only the engines its own configuration supports (PubMed,
  Wikipedia, and SearXNG only when a URL is configured). Corpus sharing is a
  project plus the circles allowed to read it, also off by default; only a
  display name (at most 40 characters) and a size bucket (`S|M|L`, from
  document count) are advertised. Worker-off still means no roles at all.
- **Search executor** (`p2p/worker.py`, `web_search.py`). A search task
  carries only a public query, in a packet with no Γ, predecessors or
  conversation; the requester derives it with `strip_private_details` and
  its glossary/private terms and sends nothing if that cannot be done. The
  worker accepts one short line (not a document), requires a shared trusted
  circle (not *my own devices*), checks its egress policy for each engine and
  records the query, circle and member it ran for in its own ledger. Results
  are bounded titles, URLs and snippets, signed like any result.
- **Corpus executor** (`p2p/worker.py`, `lce_adapter.py`). A corpus task is
  refused with `E_ROLE_UNAVAILABLE`, before retrieval, unless the requester
  belongs to a circle the corpus is shared with. It reads only the selected
  project's roots, returns at most five bounded passages with a neutral
  citation (document title and span id, never a path), and records the
  passages, count and bytes in the worker ledger.
- **Requester rules** (`engine/scheduler.py`, `engine/orchestrator.py`,
  `chat.py`, `egress.py`). Search sends show the public query, circle, member
  and executor kind in the receipt, and say the requester cannot verify the
  engine. Corpus results are labelled in `role_sources` with the member and
  circle the requester sent to, never the worker's claim; they stay out of
  glossary/memory. They are treated as the requester's passages for egress:
  a packet carrying them reaches only the local pool or a circle peer with
  `circle_passages` on (or the own-devices switch), and a third-party model
  only with `privacy.third_party_passages`; otherwise the dependent task runs
  locally or fails honestly.
- **UI and docs**: Settings → Swarm has the search switch and the corpus
  project/display name, each circle card has a “Share corpus with this circle”
  switch, and the Swarm panel explains that every admitted peer sees the name
  and bucket. English and Spanish strings, architecture, limitations and user
  guide were updated.
- **Tests**: `tests/test_node_executors.py` covers opt-in defaults, worker-off,
  engine lists, the private-term query guard, document-like query refusal,
  non-member/unshared-circle refusals with nothing searched or retrieved,
  worker ledgers, neutral citations, the passage gate for peers and model
  services, real loopback search and corpus in a shared circle, and the local
  pool path. Network calls are faked.

**Teams and honest partial results, WP5 (D-019).**

- **Stored plan templates** (`swarmbly_app/teams.py`, `tests/test_teams.py`).
  A team is a named list of steps with an instruction template (`{request}`),
  an optional node role and dependencies on earlier steps only. User teams
  live in `<data>/teams.json` and project teams in `<project>/teams.json`,
  validated on load and on save (at most 12 steps, bounded names and
  instructions, known roles, unique ids, no forward edge and therefore no
  cycle); writes are atomic and mode 0600. Three neutral built-in examples are
  read-only and can only be duplicated.
- **Running a team** (`engine/orchestrator.py`, `chat.py`, `api/__init__.py`).
  `Orchestrator.run(team=…)` builds the plan from the template instead of
  calling the router and the planner, substitutes the user's request and
  passes the step roles as `task_roles`. The same template runs on one node
  (local pool with every role) or across circle members by role. No new wire
  message: the task plane stays 0.2. Every gate still applies: lane/tier,
  circle admission, the egress gate, passage rules, the WP4b public-query
  guard and corpus provenance; a team never widens a permission.
- **Teams API and UI** (`api/__init__.py`, `web/js/teams.js`,
  `web/js/chat.js`, `web/index.html`, `web/i18n/*.json`). List, create, edit,
  delete, duplicate a built-in, and a composer selector that runs the chosen
  team for one message, with English and Spanish strings. The Teams view says
  what a team is and that the stored templates are local.
- **Honest partial results** (`engine/scheduler.py`,
  `engine/orchestrator.py`, `chat.py`). `run_levels` records a state per step
  (`completed`, `failed`, `blocked`), with a stable reason (`node_lost`,
  `deadline`, `policy_refusal`, `role_unavailable`, `no_worker`, `failed`).
  A failed step no longer aborts the plan: independent steps continue, and
  every dependent step is marked `blocked by <step>` and is not run. The
  answer assembles the completed steps and appends a note naming each missing
  step and why; the metadata carries `status` (`complete` / `partial` /
  `failed` when nothing usable completed), `steps` and `missing_steps`. A
  failed run goes through the normal error path and still keeps its per-step
  record. The receipt is unchanged in meaning: only what was really sent.
- **Lists** (`chat.py`, `recipes.py`). Recipe 4 keeps its per-item statuses;
  a failed wave marks its own items `failed` with the reason and later waves
  continue. The table summary and metadata report the failed count, and the
  answer names the waves that failed.
- **Stops and coordination** (`engine/scheduler.py`). A user stop cancels the
  run and stays `stopped`, never a partial answer. The requester remains the
  only coordinator: if it goes away the run ends; no plan migration.
- **Tests**: `tests/test_teams.py` covers validation (cycles, forward and
  self dependencies, unknown role, bounds, duplicate ids), read-only
  built-ins, per-user/per-project storage, the API and the en/es strings;
  `tests/test_teams_run.py` covers a team entirely on the local pool, the
  same team across two real loopback nodes in a shared circle with role
  placement, a node stopped mid-run (partial answer, missing step named,
  dependent blocked), nothing completed (`failed`, not `partial`), user stop,
  chat status, a failing recipe-4 wave that keeps the other waves, and a
  no-team regression. Network calls are faked.
- **Docs**: architecture, this changelog, the user guide (en/es) and
  limitations describe teams, partial answers and the single coordinator.

**Honest peer classification, WP2 (D-017).**

- **Destination class `CIRCLE`** (`swarmbly_app/egress.py`,
  `swarmbly_app/p2p/circles.py`). A peer send is classified by the circle
  service: a member of a valid shared manifest is `CIRCLE` with its
  `circle_id`; the explicit *my own devices* mode is `OWN_NETWORK`; a peer
  outside every circle is refused, never labelled. `Policy` admits `CIRCLE`
  only through that classification.
- **Peer sends through the egress gate** (`swarmbly_app/p2p/node.py`,
  `engine/scheduler.py`). `NodeManager.dispatch_async` calls
  `egress.check_call` with purpose `FRAGMENT` before it writes a packet; a
  refusal raises before `_write`, so no bytes leave. Attempts keep the real
  destination class for the receipt.
- **Receipts tell the truth** (`swarmbly_app/chat.py`, `web/js/chat.js`).
  The hard-coded `OWN_NETWORK` is gone: a circle send shows `CIRCLE`, the
  circle name and the member's display name plus short node id; a blocked
  peer is not counted as a send. A list wave also reports how many document
  passages reached each destination.
- **Per-circle `circle_passages`** (`swarmbly_app/p2p/circles.py`,
  `swarmbly_app/config.py`, `api/__init__.py`, `web/js/monitor.js`). Stored
  with the circle on this node, off by default, independent of
  `privacy.third_party_passages`. Recipe 4 attaches passages only to the
  peers of circles whose switch is on: in a mixed swarm the grounded wave is
  sent to those members and never to the others. *My own devices* mode uses
  the equivalent `circle.own_devices_passages` switch (also off by default).
  An existing `third_party_passages=true` does not turn either on.
- **Docs and tests.** `ARCHITECTURE.md` now states the exact rule instead of
  leaving passages unaddressed; the user guide explains the receipt classes
  and both switches. New tests cover classification per mode, the gate
  refusing a non-member before any write, the receipt naming circle and
  member, passages only with the switch on, and the migration default.

## Earlier versions

0.1.0 to 0.7.0 (October–November 2026): [`history/CHANGELOG_0.1-0.7.md`](history/CHANGELOG_0.1-0.7.md).

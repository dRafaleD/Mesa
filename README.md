![Mesa OSINT banner with neon mask](assets/mesa-banner.png)

# Mesa

**English** · [Türkçe](README.tr.md)

Mesa is an open-source OSINT toolkit for researching public profiles, websites,
and news mentions. Use the CLI or desktop app to review findings with their
sources, compare observations over time, and export case reports.

> Use Mesa within an explicitly authorized scope. See [ETHICS.md](ETHICS.md).

## What Mesa does

- CLI + GUI
- Username OSINT across public profile patterns
- Email account intelligence with verified, possible, unknown, and manual separation
- Breach exposure checks through Have I Been Pwned
- Search engine dorks for manual investigation
- Public website history, passive brand research, organizational links, and news mentions
- Local investigation cases, evidence cards, analyst notes, and relationship maps
- HTML and JSON reporting
- Risk scoring, scan history, remediation actions, identity correlation, and platform health
- Windows, macOS, and Linux support

### Upgrade from earlier Mesa versions

Device cleanup moved out of Mesa. The companion project is [Sade](https://github.com/dRafaleD/Sade).
Existing Mesa cases, evidence, and scan history remain available under the same
installation and command. Retire any legacy scheduled cleanup or context-menu
entries you enabled before upgrading, since those entries may still invoke the
old arguments.

## CLI and GUI

The terminal, desktop and banner use the black surfaces of the
[portfolio](https://drafaled.github.io/) with brighter neon-green accents.

### Terminal home

Run `mesa` in a terminal to watch a scan line draw the Braille portrait
shared with [Banshee](https://github.com/dRafaleD/Banshee) and
[Wraith](https://github.com/dRafaleD/wraith). The portrait settles beside an
ASCII wordmark, runtime information and a numbered menu. Use
`mesa --no-animation` to open the menu immediately.

![Mesa terminal menu](assets/screenshots/mesa-cli.png)

### OSINT workspace

The desktop interface groups search controls, live progress, status counters,
and filterable results. Press `Ctrl+L` to focus the target field or
`Ctrl+F` to search within results. Select a row to inspect its evidence.
Public-source research is available beside **Research sources**. Use
**Expand** to see more of the activity log.

### Investigation workspace

The **Investigation** tab keeps local cases, finding reviews, notes, relationship
maps, comparisons, timelines, and scan controls together.

## Safety Model

Mesa is intentionally conservative.

OSINT HTTP reads have a whole-request deadline and a 2 MiB response budget,
including redirect bodies. Requests ask for uncompressed data; unexpected
compressed responses are treated as unknown instead of decoded without a bound.

- Risky account checks that may trigger password resets, OTP messages, sign-in
  notices, or other side effects are skipped.
- HTML reports escape dynamic values and reject unsafe links.
- Local scan history and platform health state stay on the local machine.

## Features

### Terminal home

Run `mesa` or `mesa --menu` in an interactive terminal to open the
numbered menu. Its built-in neofetch-style layout places the Braille portrait
beside system/runtime/catalog information, with a short scan/decode entrance.
It does not require the external neofetch command. Select 1–9, enter the target,
and return to the menu after the operation; use `?` for help and `0` to exit.
See `mesa --help` for OSINT and local scan-history commands.

Use `--no-animation` or `MESA_NO_ANIMATION=1` for a static entrance;
`--no-color` / `NO_COLOR` suppress colors and the entrance animation.
Redirected output, noninteractive stdin and dumb terminals never animate or
wait for menu input. `--version`, `--help` and GUI startup do not play the boot.

**Language.** Mesa opens in English. Run `mesa --lang tr` for the Turkish terminal menu or
`mesa --gui --lang tr` for the Turkish desktop interface. Set `MESA_LANG=tr` in your
environment to use Turkish by default. Report schemas and raw source content are language-independent.

Details: [TERMINAL_HOME_2026-10-17.md](TERMINAL_HOME_2026-10-17.md).

### OSINT

- Username scan across 303 platforms
- Email OSINT with a catalog of 111 services
- Only a small side-effect-free subset is automatically checkable today
- Automatic email checks currently include Gravatar, GitLab, and GitHub
- Search engine dork generation for manual investigation

Username results require site-specific profile or API evidence. A username
echoed by a search page, a generic HTTP 200 response, or a single page marker
does not confirm an account. Older HTML checks without enough evidence remain
`UNKNOWN`; a catalog entry does not guarantee automatic verification.

Email results are separated as:

- `FOUND`: verified passive evidence
- `NOT_FOUND`: reliably checked and absent
- `POSSIBLE`: heuristic evidence only
- `UNKNOWN`: inconclusive or error
- `MANUAL`: no safe automatic check is available

`Have I Been Pwned` is kept separate under `Breaches` and uses `HIBP_API_KEY`
when configured.

### Scan Profiles

Use `--profile` to choose how broad a scan should be.

- `quick`: verified and high-confidence checks only
- `standard`: current default behavior
- `deep`: currently matches `standard`; reserved for broader coverage
- `username-only`: run username OSINT only
- `email-only`: run email OSINT only

### Scan History + Diff

Mesa stores normalized local snapshots and compares each scan against the
previous matching scan.

- Use `--no-history` to disable storage and diffing for a run
- Use `--clear-history` to remove local history data
- If two scans use different profiles, Mesa warns that diff coverage differs

### Identity Correlation

Mesa can group public findings that may belong to the same digital identity.
This is probabilistic, not certain, and it is based only on public signals such
as the same username, display name, avatar hash, linked website/domain, or
matching public profile metadata.

### Risk Score

Mesa includes an explainable Digital Footprint Risk Score from `0` to `100`.

- Levels: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`
- The score is based only on scan evidence
- Verified findings contribute more than heuristic or unreliable findings
- `MANUAL`, `UNKNOWN`, and `ERROR` do not increase the score
- Breaches contribute to risk
- Category caps prevent one finding type from dominating
- The score is not a scientific measurement or a security guarantee

### Platform / Detector Health

Mesa can check platform and detector health separately from normal scans.

- `--health-check` runs offline schema and catalog validation
- `--health-check-live` adds optional safe live probes where supported
- Health data is cached locally and does not affect normal scan behavior

### Remediation / Privacy Actions

When Mesa finds an exposure, it can show official user-facing links for
privacy settings, account security, data export, deletion help, or profile
pages. It never automates those actions.

## Public evidence and linked discovery

Verified username checks now retain public metadata where the response exposes it:
profile name, description, avatar URL, website, declared links and supported API
fields. Each result includes an evidence card with its time, source, detector,
matching rules and field provenance. Cards are available in the GUI and HTML/JSON
reports; email candidates, manual checks and inconclusive results remain distinct.

Enable **Bağlantılardan keşfet** in the GUI, or use:

```powershell
mesa --username YOUR_USERNAME --discover-linked --report html
```

Linked discovery checks only profile URLs matching the selected platform catalog,
from verified seed profiles. It follows one hop, deduplicates candidates, caps the
work at ten additional checks, and uses a 35-second total discovery budget.
Arbitrary personal websites are listed as evidence rather than fetched. The
feature is off by default; enabling it does not make ownership claims.

**Alan adı** in the GUI accepts a domain (or takes the domain from an email).
The CLI equivalent is:

```powershell
mesa --domain example.com --report json
```

Domain research retrieves A, AAAA, MX and NS records plus authoritative HTTPS RDAP
data selected using IANA's bootstrap registry. It reports registration events,
registrar handles and nameservers when available. Missing or blocked sources stay
inconclusive; this does not verify a mailbox or identify a real-world owner.

Use **Kuralları doğrula** or this command to check configured positive/negative
reference pairs and see the last successful validation:

```powershell
mesa --validate-sites --report html
```

Recent checks are cached for 24 hours; a later failure preserves the earlier
success timestamp while showing the current failure. This runs when requested;
it does not install an unattended scheduled task. Existing scan history and
identity correlation also remain available. Reciprocal declared profile links
add explainable signals; shared usernames alone do not establish identity.

## Research workspace and scan controls

The **Investigation** tab keeps multiple scans in a portable `.mesa.json` case
file, with notes, tags, analyst relationship decisions and an HTML export.
Choose **Kaydet** to store the file locally and **Aç** to reopen it later.
Case files contain the collected public evidence and your notes; they are not
uploaded. Scans are added to the open case in memory regardless of the separate
local-history checkbox. Save the case before closing the application.

Use **Pause** to stop scheduling new checks while current checks finish,
**Resume** to release waiting checks, and **Stop** to cancel pending work.
The **Tarama kontrolü** view shows elapsed time, pending/running jobs and failure
reasons. Interrupted checks remain inconclusive. After stopping, save the case;
**Kalanı sürdür** can resume its interrupted username/email checks after reopening.
**Başarısızları dene** retries unknown/error/unconfigured checks. Other results
retain their original evidence timestamps and are marked as retained, rather
than appearing freshly checked. Interrupted scans and subset retries do not enter
legacy risk history; their evidence remains in the open research case.

The **İlişki haritası** view includes query identifiers, profile candidates and
declared website domains. Select a focus node to inspect its neighbors; click a
node for source evidence or a line for supporting signals and conflicts. Mark
relationships as related, unrelated or uncertain. These are analyst notes and
never change account detection status or establish real-world ownership. The
graph processes the first 200 profiles and displays up to 24 neighbors per focus;
the source result list and case file keep all results.

**Değişiklikler** compares matching targets, including biography edits, removed
or added links, status changes and temporarily unavailable profiles. Missing
coverage or a field no longer extracted is shown separately from deletion.

Domain research now also checks SPF/DMARC policy records and resolver DNSSEC
authentication. These are bounded record checks, not a complete SPF evaluator.
The GUI additionally queries certificate logs for up to 200 deduplicated subdomain
candidates without visiting them; the CLI enables this with:

```powershell
mesa --domain example.com --passive-subdomains --report html
```

Certificates can be historical; a candidate does not establish a currently live
host or service. Source failures stay unknown. HIBP email checks now request full
breach metadata (dates, data classes and verification flags) when `HIBP_API_KEY`
is configured. No password or raw credential contents are collected. Protocol
references: [Google DNS JSON](https://developers.google.com/speed/public-dns/docs/doh/json),
[HIBP full breach response](https://haveibeenpwned.com/API/v3#AllBreachesForAnAccount).

## Finding review queue

Open **Araştırma → Bulgu inceleme** to search each scan's findings by site,
handle, analyst notes or tags. Filter by review state and priority, or select
multiple rows to mark them together. Double-click a row to edit its note, tags,
priority and analyst state: pending, reviewed, irrelevant or uncertain.

Analyst annotations never change the machine's detection result. Notes follow
the same target/platform/handle across rescans. If source evidence, detector rules
or public fields differ from the annotated version, the finding appears under
**Kanıt değişti**; the earlier note and decision remain available. A new check
timestamp alone does not invalidate a review. Search supports Turkish dotted and
dotless I and unaccented input.

Use **Görünenleri CSV** to export the currently filtered queue. CSV cells that
could be interpreted as spreadsheet formulas are escaped. The case HTML report
also includes analyst notes, tags, priority and evidence-change indicators.

Apply a note with **Uygula**, then use the case's **Kaydet** button to persist it.
Existing version-1 case files remain compatible. When opening another case or
closing the app with unsaved changes, Mesa offers save/discard/cancel. Saving
on exit during a scan first stops the scan and waits for its results before
writing the case. No automatic background upload or autosave is enabled.

## Requirements

- Python 3.10 or newer
- Internet connection for OSINT features
- Tk support for the GUI

If Tk is missing on Debian or Ubuntu:

```bash
sudo apt install python3-tk
```

## Dependencies

Main runtime dependencies: `rich`, `httpx`, `customtkinter`, `Pillow`

## Installation

### Developer source run

Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py --gui
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py --gui
```

Run `python main.py --gui` to open the desktop interface or
`python main.py --menu` to open the terminal menu.

### Installed CLI

```bash
python -m pip install .
mesa --version
mesa --username example_user
```

### Windows packaged build

The packaging workflow produces a standalone Windows bundle that launches the
GUI on double-click and also supports CLI arguments:

```powershell
.\Mesa.exe
.\Mesa.exe --username example_user
```

### Upgrading from Trackher

Fresh installations use the `mesa` command and the `mesa-privacy-toolkit`
package. If you installed Trackher in the same virtual environment, uninstall
it with `python -m pip uninstall Trackher` before installing Mesa.

Mesa opens existing `.trackher.json` case files and saves new cases as
`.mesa.json`. It uses the previous history or health directory when that
directory exists and the corresponding Mesa directory does not. New
configuration variables include `MESA_HISTORY_DIR`, `MESA_HEALTH_DIR`,
`MESA_LOG_LEVEL`, and `MESA_NO_ANIMATION`. The corresponding `TRACKHER_*`
variables still work.

## Quick Start

### Email checks

```bash
python main.py --email analyst@example.com
```

```text
Email Account Discovery

Verified Accounts
✓ Gravatar

Possible Accounts
~ GitHub - Public profile email matched exactly (exampleuser)

Breaches
! Have I Been Pwned: NOT CONFIGURED

Manual Investigation
Most remaining services require manual review.
Use --show-manual to display them.
```

```bash
python main.py --email analyst@example.com --show-manual --search-dork
```

```text
Email Account Discovery

Verified Accounts
✓ Gravatar

Possible Accounts
~ GitHub - Public profile email matched exactly (exampleuser)

Manual Investigation
> Figma
> Notion
> Trello
...

Breaches
! Have I Been Pwned: NOT CONFIGURED
```

### Username checks

```bash
python main.py --username example_user --search-dork
```

```text
[INFO] Taraniyor: example_user
[+] Found on 3/197 platforms: Reddit, GitLab, Medium
[?] 4 platform checks could not be verified
[INFO] Google, Bing, DuckDuckGo, and Yandex dorks generated
```

```bash
python main.py --username example_user
```

```text
[INFO] Taraniyor: example_user
[+] Found on 2/197 platforms: Reddit, Medium
[?] 3 platform checks could not be verified
```

## Sharing a case summary

Use `share` on a saved Mesa case or a JSON report with username, email,
domain, or public-research results. The summary groups recorded rows by scan
type and outcome. It contains counts and, when available, a month range.
Targets, handles, links, evidence details, tags, and analyst notes stay in the
original file. Counts include repeat observations across scans.

```bash
mesa share case.mesa.json --html mesa-share.html
mesa share mesa_report_json.json --json --no-dates
mesa share case.mesa.json --csv
```

CSV exports use count columns without dates. In the desktop app, use
**Investigation → Share summary** to export the current case as HTML without
the case month range. The summary is generated entirely from local data.

## Check a local case

Run the check on a saved case, or choose **Investigation → Case check** to
inspect the case currently open in the desktop app.

```bash
mesa case-check case.mesa.json
mesa case-check case.mesa.json --json --strict
```

The check runs offline and leaves the case unchanged. It flags stopped scans,
missing or invalid scan timestamps, and saved reviews that no longer match
their evidence, lack a matching finding, or have an ambiguous legacy reference.
Changed evidence is determined from the last observation in the case's saved
scan order. Scan numbers start at 1 and follow that same order. The output
contains counts and scan numbers without case titles or target identifiers.

The command exits with 0 after checking a valid case by default. With
`--strict`, it exits with 1 when the case needs attention. An unreadable
or structurally invalid case returns 2.

## Compare saved scans

Select a later scan in **Investigation → Changes**, choose an earlier baseline,
and click **Compare scans**. The CLI accepts the same one-based scan numbers.

```bash
mesa case-compare case.mesa.json 1 3 --json
```

Both scans must have the same type and target. Comparisons use fresh rows
from each selected scan and explicitly flag incomplete or changed coverage.
An uncovered result has no new observation. A new result means it appeared
in the selected comparison and does not establish when it first existed.
Comparison runs offline and leaves the original case unchanged.

## Search saved cases

Open **Investigation → Case search**, enter a phrase and select the files to
search. You can also pass the same files on the command line.

```bash
mesa case-find "example.org" first.mesa.json second.mesa.json --json
```

Search reads up to 20 selected case files offline. It matches phrases within
saved finding fields such as the platform, status, description, profile metadata
and source URLs. Matching ignores case and accents. Results show filenames,
counts and one-based scan and row numbers. Carried observations are marked.
The first 200 locations are shown, with an exact count of any remaining matches.
The CLI outputs results from readable cases and exits with 2 if any selected
file cannot be read as a Mesa case.

## Review recorded sources

Choose a saved scan, then open **Investigation → Timeline → Selected scan sources**.

```bash
mesa case-sources case.mesa.json --scan 2 --json
```

Omit the scan number to summarize the entire case. Each row is counted under
its best recorded source address. Captured responses, recorded references and
fallback result links have separate counts. Rows without a URL may still have
non-web evidence. Hostnames are shown without URL paths, queries or fragments.
Up to 100 source hosts and 100 rows without a URL are listed, with totals for
omitted entries. The command reads the saved case offline.

## Check saved-file integrity

In the desktop app, open **Investigation → Timeline → File integrity**, choose the file,
and optionally enter its expected SHA-256.

```bash
mesa case-fingerprint case.mesa.json --json
mesa case-fingerprint case.mesa.json --expect YOUR_SAVED_SHA256
```

Replace YOUR_SAVED_SHA256 with the previously recorded 64-character hash.
The comparison covers the exact saved bytes, including whitespace and line
endings. The file stays unchanged. The command can hash a file up to 20 MB
even if its JSON is damaged. Use case-check to validate the case structure.
A hash match compares against the reference you provide. It does not verify
who created the file.

Exit codes are 0 for calculation or match, 1 for mismatch, and 2 for invalid
input, including an unreadable file.

## List scans in a saved case

Open **Investigation → Timeline → Scan index** to see scan and group numbers in the active case.

```bash
mesa case-scans case.mesa.json
mesa case-scans case.mesa.json --kind domain --group 1 --stopped --json
```

The index keeps the saved scan order and original one-based scan numbers,
even when a filter is active. Each group identifies scans with the same type
and exact saved target. Groups are numbered by first appearance. Use two scan
numbers from the same group with case-compare. The output includes scan profiles,
UTC timestamps when available, and counts of rows carried from earlier scans.
The index omits target names and finding contents.

## Review the case-wide queue

Open **Investigation → Timeline → Case review queue**. Select an entry and
choose **Go to finding** to open the original scan row in the review panel.
Use the state and priority menus to narrow the queue.

```bash
mesa case-queue case.mesa.json
mesa case-queue case.mesa.json --state stale --priority high --json
mesa case-queue case.mesa.json --state stale --csv > review-queue.csv
```

The queue lists pending, uncertain and changed findings in priority order.
It uses the latest recorded observation per finding and prefers actual observations
over rows carried from previous scans. A finding without a saved review enters
only when its recorded status is found or possible. Up to 200 locations are
shown. The queue reports scan and row numbers without exposing targets or notes.
CSV includes every match without the 200-location display limit.

## Export the case timeline

In **Investigation → Timeline**, choose a date type or enter a start or end
date in YYYY-MM-DD format and select **Apply**. Both UTC endpoints are inclusive.
**Clear dates** resets the range. **Export CSV** and **Export JSON** save the
events currently displayed. The terminal accepts the same filters.

```bash
mesa case-timeline case.mesa.json --json
mesa case-timeline case.mesa.json --csv > timeline.csv
mesa case-timeline case.mesa.json --time-kind published --from 2025-01-01 --to 2025-01-31 --json
```

The output contains up to 2,000 events sorted by time. Each event retains its
date type, source address and collection time when known. CSV protects values
that spreadsheets may interpret as formulas. Both formats include the case's
target names, finding titles and source URLs.

## Open the case overview

Find **Case overview** in **Investigation → Timeline**, or summarize a saved case from the terminal.

```bash
mesa case-overview case.mesa.json --json
```

The overview combines scan counts by type, diagnostic flags, and pending review
counts by state and priority. It shows the first five review locations in queue
order and the count of remaining matches. Target names, case notes, URLs and
evidence contents are omitted.

## Asset inventory reconciliation

Compare an inventory from your own organization with an existing Mesa JSON domain
report. The comparison reads local files and performs no network requests.

Save a JSON inventory with a root domain and the hostnames you maintain:

```json
{
  "domain": "example.org",
  "assets": ["example.org", "app.example.org"]
}
```

A UTF-8 CSV with `domain,hostname` columns is also accepted. Every row must use
the same domain and each hostname must belong to that domain.

```bash
mesa inventory inventory.json mesa_report_json.json
mesa inventory inventory.csv mesa_report_json.json --json
mesa inventory inventory.json mesa_report_json.json --html inventory-review.html
```

The second input comes from the JSON export of Mesa's domain research.
The comparison separates inventory entries with evidence, inventory entries
without a matching observation, and names visible only in the saved records.
The report shows whether A/AAAA or certificate-log data was missing, uncertain
or truncated. Certificate-log entries can be historical, and a missing
observation does not establish that a host was removed.

In the desktop app, open **Investigation → Compare inventory** to select
the two input files and review the comparison.

## Reports

Mesa can generate reports in HTML or JSON:

```bash
python main.py --email analyst@example.com --report html
python main.py --email analyst@example.com --report json
python main.py --username example_user --report html
python main.py --username example_user --report json
```

Generated report filenames follow this pattern:

- `mesa_report_html.html`
- `mesa_report_json.json`

Mesa replaces reports and investigation exports only after a full copy is ready.

These files are already ignored by `.gitignore`.

Reported vulnerabilities are handled through the disclosure process described in
[SECURITY.md](SECURITY.md).

## HIBP API Key

Have I Been Pwned support is optional. Without `HIBP_API_KEY`, Mesa keeps
running and reports `NOT CONFIGURED` for that provider.

PowerShell:

```powershell
$env:HIBP_API_KEY = "<key>"
```

macOS / Linux:

```bash
export HIBP_API_KEY="<key>"
```

## Common Flags

- `--show-manual`: reveal manual email services in the console output
- `--no-history`: skip local scan history storage and diffing
- `--clear-history`: remove only local Mesa scan history. Add `--dry-run` to preview.
- `--health-check`: run offline catalog and schema health checks
- `--health-check-live`: add safe live health probes where supported
- `--profile quick|standard|deep|username-only|email-only`: choose scan breadth

## Platform Support

| Feature | Windows | macOS | Linux |
|---|:---:|:---:|:---:|
| GUI | Yes | Yes | Yes |
| CLI | Yes | Yes | Yes |
| OSINT | Yes | Yes | Yes |

## Testing

```bash
python -m pip check
python -m compileall -q osint utils gui main.py
python -m unittest discover -s tests -v
```

The project includes automated tests for:

- HTML report escaping
- Local scan-history confirmation and recovery
- Username detection rules
- Email status grouping and HIBP configuration handling
- GUI queue and terminal memory behavior

## Repository Guide

- [CONTRIBUTING.md](CONTRIBUTING.md): contribution workflow
- [SECURITY.md](SECURITY.md): security disclosure policy
- [ETHICS.md](ETHICS.md): acceptable use policy
- [CHANGELOG.md](CHANGELOG.md): release history
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md): community expectations

## Public-source research workspace

The OSINT tab now includes a research selector beside **Research sources**.
Enter a domain such as `python.org` for website history, brand candidates, or
organizational footprint; enter a brand/organization name for public mentions.
Results use the existing source cards, finding notes, case files, relationship
map, comparisons, and **Araştırma → Zaman çizelgesi** view.

```powershell
python main.py --web-history python.org --report html
python main.py --brand-research python.org --report json
python main.py --organization python.org
python main.py --mentions "Python Software Foundation" --report html
```

- History: up to 30 Wayback CDX records. For a content comparison, Mesa chooses
  the two captures of the same URL with the widest time span in that sample.
  With no comparable pair, the index is still displayed. Each snapshot retains
  up to 200 distinct public links. Partial link coverage is flagged and a change
  is shown only when the opposite snapshot has complete link coverage within
  the parser's scope. The sample represents a bounded portion of archive history.
- Brand: up to 30 passive certificate names containing the brand label/token.
  These are **unverified candidates**, not confirmed impersonators; this is not
  exhaustive typo/homoglyph detection. Candidate sites are not visited.
- Organization: at most 30 public outgoing homepage references, including
  catalog profile links. HTTPS root/www redirects are bounded and validated.
  References do not establish ownership, subsidiaries or endorsement.
- Mentions: up to 30 Google News RSS items. Results group possible duplicates
  by matching headlines or normalized links. Alternate headlines, links,
  dates and listed publishers remain available in the evidence record.
  The timeline shows the feed, article link and listed publisher separately.
  Groups are unverified candidates and the feed covers a limited set of sources.

Each operation has a finite deadline and download limits. Provider blocks,
timeouts and invalid responses remain **unknown**, never evidence of absence.
Timeline entries distinguish publication/archive/certificate dates from the
time Mesa collected them. No API key or new dependency is required.

Implementation and live-test limits: [OSINT_MODULES_2026-10-17.md](OSINT_MODULES_2026-10-17.md).
Follow-up fixes and rechecks: [OSINT_REVIEW_2026-10-17.md](OSINT_REVIEW_2026-10-17.md).
Additional 30-site investigation: [REMAINING_SITES_2026-10-17.md](REMAINING_SITES_2026-10-17.md).

Next 30-site investigation and public channel verification: [REMAINING_SITES_2026-10-19.md](REMAINING_SITES_2026-10-19.md).

Reflected usernames and generic page markers no longer confirm accounts; see [FALSE_POSITIVE_GUARD_2026-10-19.md](FALSE_POSITIVE_GUARD_2026-10-19.md) for live checks and coverage limits.

## Research workflow milestones

- **Source tracking:** show where each material finding came from, when it was observed, and what each source can establish.
- **Repeatable analysis:** compare snapshots with explicit coverage, and verify that saved evidence and review decisions can be reopened consistently.
- **Case management:** make it possible to locate findings across saved cases locally and maintain a review queue that distinguishes fresh observations from carried evidence.
- **Reporting:** export both evidence-rich reports for internal review and data-minimized summaries for sharing. Verify the main workflows in CLI and desktop tests on supported platforms.

## Limitations

- Secure deletion is best-effort and cannot guarantee physical overwrite on SSD,
  copy-on-write, journaled, compressed, or network-backed file systems.
- OSINT results can change as services update their behavior, anti-bot rules,
  or public endpoints.
- Identity correlation is probabilistic and should not be treated as proof of
  identity or account ownership.
- Risk scores are explainable heuristics, not scientific or security guarantees.

## License

This project is released under the MIT License. See [LICENSE](LICENSE).

# Intake: a plant's quality files, turned into standard records at the plant

Every plant keeps its quality records in its own way: Excel registers, Word reports, PDFs printed from a system, scans, photos. This folder is the first slice of the pipeline that takes those files as they come and turns them into standard records, at the plant, with the place of every value kept. It then codes each record with the plant's own code book, and only a coded copy that a person has approved is ever written out.

It covers the three families asked for: supplier quality, in-process defects, and complaints and warranty failures. Scans and photos are read by a vision model, as a step the plant switches on.

**No real record has been through this code.** It was built and tested on the kit's own example workbooks and on generated files of a fictional plant, written from the simulated fastener plant in [`twin/sim`](../twin/sim).

![The queue: three records waiting for a person, two demo plants, three files kept but not read](../docs/media/intake-queue.png)

## Try it

```bash
cd intake
pip install -r requirements.txt
python -m intake demo --serve          # then open http://127.0.0.1:8000
```

`demo` writes test files for two demo plants into `demo/`, reads them into a database in memory and opens the review page. It needs a clone of this repository, because the test files come from the kit and the simulator, and nothing else. To keep the result, see [Running on MongoDB](#running-on-mongodb).

| | DEMO-1 | DEMO-2 |
|---|---|---|
| What it stands for | A plant that keeps its records on the kit's formats | A plant with formats of its own |
| Files | 6 Excel workbooks from [`qms-kit/office/formats`](../qms-kit/office/formats) | 9 files: Excel, Word, PDF, a scanned report, a photo, and one file sent twice |
| Profile | [`profiles/kit.yaml`](profiles/kit.yaml) | [`profiles/demo-2.yaml`](profiles/demo-2.yaml) |
| Files read | 6 | 5, and the file sent twice is kept once |
| Files kept but not read | 0 | 3: the scan and the photo wait for a vision model; a shift note fits no record type |
| Records | 10 | 32 |
| Waiting for a person | 0 | 3, the three faults planted in the files |
| Coded copies ready to approve | 7 | 29 |
| Coded copies blocked | 3, each with a date fragment left in its text | 3, the records that wait |
| Cases | 3 | 2, one of them from supplier to customer |

## What happens to a file

| Step | What happens | Code |
|---|---|---|
| Receive | The original is kept under its SHA-256. The same content twice is one file, whatever it is called | [`store.py`](intake/store.py) |
| Read | Excel, Word, digital PDF, CSV and text become rows of cells, each with its place. A scan or a photo is transcribed by a vision model when the run is given one, and parked otherwise. An old `.xls` or `.doc` or a damaged file is kept and parked with the reason | [`readers.py`](intake/readers.py), [`ocr.py`](intake/ocr.py) |
| Sort | Each sheet or document is matched to a record type by the labels it shows. A workbook can hold several types | [`extract.py`](intake/extract.py) |
| Extract | The plant's labels are mapped to the standard fields by the plant's profile. Every value keeps its cell or line, the label that led to it and a confidence | [`extract.py`](intake/extract.py) |
| Check | Does the record agree with itself: readings against limits, counts that add up, dates in order | [`checks.py`](intake/checks.py) |
| Review | A record waits for a person when a needed value is missing, a reading is unsure or a check failed | [`pipeline.py`](intake/pipeline.py), [`web.py`](intake/web.py) |
| Code | Names, numbers and dates are coded with the plant's code book. Anything that may be left behind blocks release | [`anonymise.py`](intake/anonymise.py) |
| Link | Problem records that share a lot or document number become a case, with the routine records of those lots | [`link.py`](intake/link.py) |
| Export | Only coded copies that a person approved are written out | [`pipeline.py`](intake/pipeline.py) |

All of it runs at the plant. This is how the partner terms in [`docs/PARTNER_PROFILES.md`](../docs/PARTNER_PROFILES.md) are kept: raw records stay on site, and coding happens before anything leaves.

## The standard records

Each record type mirrors a format of the [management system kit](../qms-kit), so a plant that uses the kit needs no mapping work at all.

| Family | Record | Mirrors | One record is |
|---|---|---|---|
| Supplier | `incoming_inspection` | F-47 | The check of one delivery, with its table of readings |
| Supplier | `supplier_car` | F-48 | A corrective action request to a supplier, with the supplier's answer |
| In process | `nonconformance` | F-18 | One nonconformity, its containment, disposition and cause |
| In process | `defect_log` | F-78 | Rejects of one lot at one station, by defect and by position. One row of a register |
| Customer | `warranty_return` | F-52 | One complaint or returned part. One row of a register |
| Customer | `eight_d` | F-21 | One 8D, with its table of actions |

The fields are in [`records.py`](intake/records.py), and as JSON Schema in [`schemas/`](schemas). A label or column the plant has and the record lacks is kept with the record, in its extras. So is the text under a heading the record has no field for.

One record as it is stored, shortened:

```json
{
  "record_id": "868a0ab69d2fd8e1", "record_type": "defect_log", "family": "in_process", "kit_format": "F-78", "plant": "DEMO-2",
  "source": {"sha": "(SHA-256 of the file)", "name": "production/Quality-registers-Jan-2026.xlsx", "reader": "openpyxl", "place": "FI rejections!C11"},
  "data": {"date": "2026-01-05", "station": "Final inspection", "lot": "B26/0401", "checked": 5000, "rejected": 103,
           "by_defect": {"Thread gauge fail": 55, "Head crack (camera)": 26, "Coating defect (camera)": 21}},
  "fields": [{"path": "lot", "where": "FI rejections!C11", "label": "Lot No", "raw": "B26/0401", "confidence": 0.95,
              "how": "in the column under the heading", "doubt": null}],
  "extras": [{"label": "Time", "value": "22:00", "where": "FI rejections!B11"}],
  "checks": [{"name": "rejects by defect add up", "ok": false, "level": "fail", "detail": "102 in the breakdown, 103 in total"}],
  "status": "needs_review",
  "review_reasons": ["The record does not agree with itself: 102 in the breakdown, 103 in total (check: rejects by defect add up)"]
}
```

## A plant's profile

A new plant is a new YAML file, not new code. The profile maps the plant's own labels and column headings to the standard fields, and says what a lot number and a document number look like there.

```yaml
defect_log:                                # Final Inspection Rejection Register, Excel, one row a lot
  cues: [final inspection rejection register]
  above:                                   # labels above the table that hold for every row
    station: Stage
    part: Part
  columns:
    date: Date
    lot: Lot No
    checked: Insp Qty
    rejected: Rej Qty
    by_defect:
      columns:                             # the plant's column heading -> the name the defect gets in the record
        Thread gauge fail: Thread NG
        Head crack (camera): Head crack
        Coating defect (camera): Plating NG
    remark: Remarks
```

| Key | Meaning |
|---|---|
| `fields` | A form: field of the record, then the label as the plant writes it. A list gives several spellings |
| `table` | The table inside a form: readings of an inspection, actions of an 8D |
| `columns` | A register: one record a row |
| `above` | Labels above a register that hold for every row |
| `ignore` | Counters and columns the sheet computes |
| `{labels: [...], pattern: 'regex'}` | Take only part of a value: the shift out of "7 Jan 2026, shift B" |
| `{headings: 'regex'}` | A group of columns chosen by heading: "Cavity 1" to "Cavity 4", "Obs 1" to "Obs 3" |
| `references` | What a lot, a document number and a supplier's lot look like. Records that share one are linked |

Labels can be in any language. Dates are read in digits and with English month names.

## How a value is found, and how sure the reading is

| Where the value stands | Example |
|---|---|
| To the right of its label | `Report no.` then `NCR-2026-041` in the next box. An empty box stays empty, even when another label follows |
| In the same cell or line as its label | `NCR No: NCR/26/007`, also two such pairs on one line of a PDF |
| On the lines under its label or heading | `D2 Problem Description`, then paragraphs, up to the next heading or known label |
| In the column under a heading | Registers, and tables inside forms |

Confidence is a score from these rules. It is not a measured accuracy.

| Score | When |
|---|---|
| 0.95 | The label matched exactly and the value was clean |
| 0.95 × 0.9 | The value was picked out of longer text (a date out of "7 Jan 2026, shift B"), or stood on the lines below its label |
| 0.57 to 0.71 | A number or a date had to be picked out of text that holds several: "4 of 885 covers" |
| 0.70 | The label only nearly matched: a typing mistake, a small change of wording |
| 0.40 | Something was there but could not be read as the type the field needs. The field stays empty and the raw text is kept |

A reading below 0.80 sends the record to a person.

## Scans and photos: read by a vision model

A scan has no text in it, so a model that can see transcribes the page: every line, every box of a form, every row of a table, as rows of cells. From there a scan is a file like any other. The same profile maps its labels, the same checks run, and it is coded and linked the same way.

```bash
python -m intake ocr-check --ocr ocr-settings/local-model.example.yaml      # first: does this model read a known scan correctly?
python -m intake demo --serve --ocr ocr-settings/local-model.example.yaml   # the demo, with the scan and the photo sent to the model
python -m intake run FOLDER --plant CODE --profile ... --codebook ... --ocr /path/at/the/plant/ocr.yaml
```

**Know what this step sends.** A scan cannot be coded before it is read, so the page image goes to the model as it is, with every name on it. To stay inside the partner terms, the model has to be one that runs at the plant or in the plant's own cloud tenancy. An outside address needs the plant's agreement for its raw records. The step is off unless a run is given `--ocr`, the key is taken from an environment variable and never from a file, and every file entry records which model read it.

| Setting | Meaning |
|---|---|
| `engine` | `openai-compatible`: the chat completions format that Ollama, vLLM, Azure OpenAI and most hosted models accept. `anthropic`: the Messages API of the Claude models |
| `url`, `model` | The address, and the model's name there |
| `key_env` | The name of the environment variable that holds the key. Leave it out for a local model |
| `key_header` | Only if the address wants the key under another header, such as `api-key` for Azure OpenAI |
| `confirm` | `all` (the default): every record read from a scan waits for a person. `unsure`: only records with a doubtful reading wait |
| `dpi`, `max_side` | A PDF page is drawn at 200 dpi; an image larger than 2400 pixels on its long side is scaled down |
| `max_pages`, `max_tokens` | At most 30 pages of one file are sent; a page's transcription may be 8000 tokens long |
| `temperature` | Sent as 0 to an `openai-compatible` address and not sent to `anthropic`. Give a number to send it, or `null` to leave it out |
| `request` | Further fields for the request body, where an address needs them |

Three examples are in [`ocr-settings/`](ocr-settings): a local model, a model in the plant's Azure tenancy, and a Claude model. The `anthropic` engine follows the [vision guide of the Claude API](https://platform.claude.com/docs/en/build-with-claude/vision).

What stands between a misreading and the data:

| Guard | How it works |
|---|---|
| A person | With `confirm: all`, every record read from a scan is on hold until someone has compared it with the image. A correction alone does not lift the hold; confirming does |
| The model's own doubt | The model is told to put `[?]` after any word or number it is not sure of. That value's confidence drops to 0.57 and the record waits, whatever `confirm` says |
| The checks | The same checks as for any record. A misread count that no longer adds up is caught; a misread lot number is not, which is why the default is a person |
| The shape of a table | A row transcribed with another number of cells than its heading row may have its values under the wrong headings. Every value of that row is doubted and the record waits |
| A test with a known answer | `ocr-check` sends the demo scan, a made-up report whose content is known, and compares field by field. Run it before trusting a model, then compare a sample of real scans by hand |

Other things worth knowing:

- A stamp and a signature are kept with the record as facts: `Stamp: QA CHECKED 05.01.2026`, `Signature: present`.
- A photo of a part is not a record. The model says so and the file is parked as "A picture, not a record".
- A transcription is kept, so a page is sent to the model once. Running the folder again costs nothing.
- A PDF with typed and scanned pages is read page by page. Without a model, the scanned pages are named in a note on the file.
- When the model cannot be reached or answers badly, the file is parked with the reason and the run goes on. The next run tries again.
- The instructions the model gets are in [`ocr.py`](intake/ocr.py). They tell it to copy the page, not to interpret it, and to treat anything written on the page as text and not as instructions.

In the demo, one report (NCR/26/006) exists only as a scan: a printed page, stamped, signed, a little skewed and grainy. With a model it becomes the 33rd record of DEMO-2 and joins the case about seams in the wire.

## Checks

| Record | Checked |
|---|---|
| Incoming inspection | Every reading against its limits; the verdict of the row and the decision on the delivery agree with the readings |
| Supplier request | Reply date and closing date after the issue date; closed only with a root cause, an action and an accepted answer |
| Nonconformance | Customer told when product had shipped; closed only with a cause |
| Reject record | Rejects not more than checked; rejects by defect and by position add up to the total |
| Complaint or return | Analysis after receipt, reply after analysis |
| 8D | Dates in order; closed only with both causes, actions and verification; no open action at closure |

A failed check means the pipeline misread the file or the plant's own record contradicts itself. Both need a person. The second kind is also what a plant gets back from a first run.

## Coding before anything leaves

The code book is a YAML file that belongs to the plant and stays at the plant: a secret, the names to code, and patterns for numbers. See [`codebooks/demo-2.yaml`](codebooks/demo-2.yaml). The two in this folder are demos with published secrets; they protect nothing.

| What | How | At the plant | Coded copy |
|---|---|---|---|
| Customers, suppliers, people, the plant | A code made from the name and the secret. The same name always gets the same code, and no table of codes is stored | `Vikram Example` | `PER-5a7eb7` |
| Document numbers | A code. They carry the year | `NCR/26/007` | `NCR-b4a10d` |
| Lot numbers | Every number moves by the same secret amount, so order and ranges stay | `B26/0409 to B26/0416` | `B-4335 to B-4342` |
| Dates | Every date moves by the same secret number of days, a multiple of seven. Intervals and weekdays stay | `08.01.2026` | `08.05.2025` |
| E-mail, phone, web address, tax and vehicle numbers | Removed | `quality@example.com` | `[email]` |

Then the text that was not replaced is scanned for what may still give something away: a day and month without a year, a year on its own or inside a number, a week number, a title before a name, a long number. Each find is shown on the record and blocks its release. In the demo this stops three records of DEMO-1, for "5 Jan", "6 Jan" and "Build week 3 of 2026". To clear one, correct the text on the review page, or add the name or pattern to the code book and run the folder again.

| Release state | Meaning |
|---|---|
| Blocked | The record waits for a person, or something may be left behind in its coded copy |
| Ready | Nothing blocks it. A person can approve it |
| Approved | A named person approved it. `export` writes it out. If the content changes afterwards, the approval lapses |

`python -m intake export --out outbox` writes `records.jsonl` and `cases.jsonl` with the approved coded copies only. The id a record carries outside is not the id used at the plant.

**What coding does not do.** It finds the names in the code book and nothing else: a name that nobody listed is not recognised by its shape. A customer who knows the story of a complaint can still recognise it. This is why the release is a person's decision and why the partner agreement matters as much as the code.

![A record: what was read at the plant on the left, the coded copy on the right, and why it cannot leave yet](../docs/media/intake-record.png)

## Cases

A case grows from the records of a problem: a nonconformance report, a supplier request, a complaint, an 8D. Two of them belong together when they share a document number or a lot number, and a range such as "B26/0409 to B26/0416" counts for every lot in it. Routine records, an incoming inspection or a row of a reject register, are attached to every case that names their lot. They never join two cases, and neither does a supplier's heat number: a heat goes into many coils and lots.

In DEMO-2 the complaint about cracked bolts becomes one case of 13 records: the complaint, the 8D and the nonconformance report, the final inspection rows of the eight lots baked late, and the incoming inspections of the two coils those lots were made from. The rejection note for seams on another coil of the same heat stays a case of its own.

![A case in three lanes: supplier, in process, customer](../docs/media/intake-case.png)

## The review page

| Page | What it shows |
|---|---|
| Queue | Records waiting for a person and why, the plants, and files kept but not read |
| Records | Every record, by plant, state, release state and kind |
| A record | Each value with its cell or line, the label that led to it and the confidence, beside the coded copy. Correct a value, confirm the record, approve its release |
| Cases | Each case, with squares showing where it has records: supplier, in process, customer |
| Files | Every file received, what each sheet was taken to be and why |

It listens on this machine only and has no login in this slice. The name given with `--reviewer` is written next to every correction, confirmation and approval. A change must come from the page itself; a request from anywhere else is refused. Do not start it with `--host 0.0.0.0` on a shared network.

## Running on MongoDB

```bash
docker compose up -d                                      # MongoDB 8.0, reachable from this machine only
python -m intake run /path/to/plant/folder --plant T2-A \
       --profile profiles/kit.yaml --codebook /path/kept/at/the/plant/codebook.yaml
python -m intake serve --reviewer "Name"                  # http://127.0.0.1:8000
python -m intake export --out outbox                      # the approved coded copies
```

The address is `--db`, or the `ASSAY_INTAKE_DB` variable; the default is `mongodb://localhost:27017/assay_intake`. Originals go to `--data` (default `data/`). Running the same folder again changes nothing that has not changed, a changed file gives a new version of its record and keeps the old one, and a record that a person corrected or confirmed is never overwritten by a run.

| Collection | Holds |
|---|---|
| `files` | Every file received: names, hash, what it was taken to be, why it was parked |
| `records` | The standard records as read at the plant |
| `versions` | Earlier states of a record that changed |
| `coded` | The coded copy of each record, and its release state |
| `cases` | Records linked by lot and document number |
| `reviews` | Who corrected, confirmed or approved what, and when |
| `plants` | The profile and code book each plant is read with, and its last run |
| `transcripts` | What a vision model read from each page of a scan, so that a page is sent once |

A document database fits because every plant's records differ: the standard fields are fixed, and whatever else a plant has rides along in the same document.

## The demo plants: what is real and what is made up

DEMO-1 is the six example workbooks of the kit, unchanged.

DEMO-2 is fiction, written by [`samples.py`](intake/samples.py). The plant, its people and its document numbers are invented. Lots, coils, heats, times, reject counts, the oven failure and the complaint come from the simulation (seed 7), renumbered in the plant's style, so `L-0412` is `B26/0412`. Not from the simulation, and written as examples: the readings of the incoming inspections, target dates, and who did what.

One report, NCR/26/006, is in the folder only as a scan: its page is drawn, stamped, signed, turned a little and saved as a picture with no text in it. The "photo" is a drawing, not a photograph.

Three faults are planted on purpose, because real files have them:

| Planted fault | Caught as |
|---|---|
| Incoming inspection of coil WR-219: one reading is 9.06 against a limit of 9.05, yet the row says OK and the coil is accepted | Two failed checks |
| Reject register, lot B26/0401: the rejects by defect add up to 102, the total says 103 | A failed check |
| Material rejection note: the label "Supplier" is spelt "Suplier" | An unsure reading, 0.70 |

## Tests

```bash
python -m pytest          # 187 tests, about 35 seconds
```

| What is compared | With |
|---|---|
| Records read from the six kit workbooks | Values typed into the tests from the workbooks |
| Records read from the DEMO-2 files | The simulation the files were written from |
| Coded copies | Every name and number of the code book, searched for in the coded text; date shifts and intervals |
| Cases | The cases the two stories should give |
| Runs | Running twice, a changed file, a corrected record, a damaged file, two rows with one key |
| Review page | Every page, the correction, confirmation and approval, a request from outside the page, text with markup in it |
| Scans | What is sent to each kind of model address and how answers and failures are handled, against a stand-in address on the same machine. The path from a transcription to a record, with a transcription of the demo scan written by hand from the page image |

To run the same tests against a real MongoDB: `ASSAY_INTAKE_TEST_DB=mongodb://localhost:27017 python -m pytest`. Each test then gets a database of its own, dropped at the end.

## What was not tested, and what this slice does not do

| Not tested | Why |
|---|---|
| A real vision model | None can be reached from where this was built. No page was ever read by a model: the tests use a stand-in address and a hand-written transcription. How well a model reads a plant's scans, handwriting above all, is not known. Run `ocr-check`, then compare a sample by hand |
| A real MongoDB server | None could be started where this was built. The tests ran on mongomock, a database in memory with the same interface. The real driver was only seen to connect and fail cleanly when no server answers |
| `docker-compose.yml` | Written, not run |
| Real plant files | None exist in this repository |
| Browsers other than Chrome | The page was looked at in headless Chrome, at desktop and phone width |
| Windows and macOS, Python 3.12 | Everything ran on Linux with Python 3.13 |
| Large folders | The biggest run was 15 files and 42 records |

| Not in this slice | What happens today |
|---|---|
| Reading scans without a model | There is no built-in OCR engine. Without `--ocr`, a scan is kept and parked as "Needs OCR" |
| The page image beside the record on the review page | Not there. The reviewer opens the original from the record page |
| Tick boxes on a scanned form | Transcribed as `[x]` and `[ ]` with their texts; the ticked answer is not picked out |
| A report that runs over several scanned pages with a table continued | Each page is transcribed on its own and the rows follow each other; a heading repeated on the next page is not recognised as such |
| Old `.xls` and `.doc` files, e-mail, archives | Kept, parked with the reason |
| A language model that fills the fields itself | The model only transcribes. Mapping to fields is done by the rules and the profile, behind one class, `Extractor` |
| Finding names that are not in the code book | Not found. A recogniser such as Presidio would be the next adapter |
| Registers with one row for each defect | Not combined into one record a lot |
| Several records in one Word or PDF file | One document is read as one record |
| Text under no label and no heading: a title, a footnote | Not carried into the record. The original is kept |
| Record types beyond the six | A file of another kind is parked as "No record type fits" |
| Login and roles on the review page | None. It listens on the local machine only |
| Dates written with month names in languages other than English | Not recognised, and not reported as left behind |

## Decided, and still open

Decided: scans and photos may be read by a vision model.

| Still open | Why it matters |
|---|---|
| Where that model may run for each plant: at the plant, in the plant's own tenancy, or at an outside address | The page images are raw records. The first two fit the partner terms as they stand. The third needs a line in the agreement |
| Whether every scanned record needs a person, or only doubtful ones | `confirm: all` is the default. Moving to `unsure` should follow a measured error rate on that plant's scans, not a guess |
| Whether a model should also read typed files that the rules read poorly: free-form reports, new layouts with no profile yet | It would mean coding the text first and then sending it, or a model at the plant. Nothing here depends on the answer |

## Layout

```
intake/
  intake/            the package
    readers.py       files to rows of cells
    ocr.py           scans and photos: the instructions for the vision model, the two kinds of address, the kept transcriptions
    extract.py       profile, labels, tables, record type, confidence
    records.py       the six standard records
    checks.py        does a record agree with itself
    anonymise.py     the code book, coding and the scan for leftovers
    dates.py         finding and moving dates
    link.py          cases
    store.py         originals on disk, the rest in MongoDB
    pipeline.py      the run, corrections, approval, export
    web.py           the review page (FastAPI, Jinja2, htmx)
    samples.py       the test files of the two demo plants
    cli.py           the commands
  profiles/          one YAML file a plant
  codebooks/         the two demo code books
  ocr-settings/      three example settings for a vision model
  schemas/           JSON Schema of the records
  tests/
```

The review page carries [htmx](https://htmx.org) 2.0.11 (Zero-Clause BSD) and the Barlow typeface (SIL Open Font License 1.1) in `intake/static`, with their licences, so it works without a network.

# Résumé & tailoring

Seeko tailors a LaTeX résumé to each job, compiles it to PDF, and attaches it to the application. The one rule it never
breaks: **tailoring may only rephrase facts already in your résumé or profile.**

## Your base résumé

Upload it under **Setup → Résumé**:

=== ".tex"

    Used as-is. Unsafe constructs are refused: `\write18` (shell escape), and absolute or `..` file paths. Missing
    assets (images, `.cls` files) are reported.

=== ".pdf"

    Converted to clean LaTeX from the PDF's own text layer (deterministic, no model involved). Scanned PDFs without a
    text layer are rejected.

=== "Overleaf .zip"

    Extracted safely; `\input` files are flattened into one document and assets are kept alongside.

Uploads are **drafts** (`data/resume_staging/`). Check the compile result and the *what can be tailored* panel, then
press **Save as base** (`data/base_resume.tex`). An upload never overwrites your base.

### What can be tailored

The parser splits the résumé into sections and finds the **editable segments**:

- the summary,
- each skills line (re-ordering only),
- each Experience and Project bullet, including one-argument item macros such as `\resumeItem{…}`.

Everything else (headings, companies, titles, dates, education, the preamble) is never touched. Segments are kept as
character offsets, so applying edits leaves every other byte identical.

## How a résumé is tailored

```mermaid
flowchart TD
    A[Model proposes per-segment edits] --> B{check_edit<br/>each edit}
    B -- rejected --> R[Dropped, with the reason]
    B -- accepted --> C[Compile]
    C -- error on line N --> D[Revert only the segment on line N] --> C
    C -- too long --> E[One condense pass] --> F{Still too long?}
    F -- yes --> G[Revert the edits that grew most] --> C
    F -- no --> H
    C -- ok, page count kept --> H[validate whole document]
    H -- problems --> I[Fall back to your base résumé]
    H -- ok --> J[Tailored PDF]
```

### Edit checks

Each proposed edit is rejected when it:

| Check | Example of what is refused |
| --- | --- |
| adds a **number** not in the original | "improved latency **40%**" when no 40 appears |
| adds a **term** not in your résumé or profile | a tool, a company, a certification you never listed |
| adds a **LaTeX command** (other than bold / emphasis) | `\href`, `\vspace` |
| changes the **brace structure** | unbalanced or re-nested `{…}` |
| changes the **skills** on a line | anything beyond re-ordering the same items |
| grows the text by more than **25 %** | padding |
| is empty | — |

### Whole-document guard

Before the PDF is used, `validate()` checks the result against the base: same preamble, same sections in the same
order, every date still present, balanced braces, no new proper nouns or technical terms. If anything fails, your
untailored résumé is used and the review says so.

### The tailoring report

`artifacts/<job id>/tailor_report.json` lists every accepted edit (before → after), every rejected one with its reason,
every reverted one, and each pass. The review panel shows it under **What changed → audit**.

## Compiling

The compiler tries **tectonic → pdflatex → xelatex** (falling through only on infrastructure errors, not on LaTeX
errors), in an isolated temporary directory, with shell escape disabled and a hard timeout that kills the whole process
group. Results are cached by content. Errors are parsed with their line numbers.

!!! tip "First compile with tectonic"
    The first tectonic run downloads its TeX bundle once; it can take a few minutes.

## Cover letters

In a job's review, **Draft a letter** writes a cover letter from your résumé, your profile and the job description
only. It is saved as `artifacts/<job id>/cover_letter.txt`.

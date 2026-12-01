# Known endpoints: job application forms (ATS)

Read this when the target is the **questions on job application forms** (or job postings)
hosted by an applicant tracking system. These endpoints are public, need no login, and
return the form definition, not anyone's answers. Reading a form is fine; never submit one.
Pace at about one request a second and use a neutral `User-Agent`.

First find the form: a job page on the organization's own site usually links or embeds the
ATS. Grep its HTML for `ashbyhq.com`, `greenhouse.io`, `lever.co`, `tally.so`,
`docs.google.com/forms`, `forms.gle`, `airtable.com/app…/form`, `jotform`, `rippling`,
`teamtailor`, `gusto`, `fillout`, `noteforms`; an `?ashby_jid=<uuid>` query parameter is an
embedded Ashby posting.

## Readable with plain HTTP

| System | Request | Notes |
|---|---|---|
| **Ashby** | `POST https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting` with `{"operationName":"ApiJobPosting","variables":{"organizationHostedJobsPageName":"<org>","jobPostingId":"<uuid>"},"query":"query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) { jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, jobPostingId: $jobPostingId) { title applicationForm { sections { title fieldEntries { ... on FormFieldEntry { field isRequired descriptionHtml } } } } } }"}` | `field` is a JSON scalar: `title`, `type` (`String`, `LongText`, `File`, `Boolean`, `ValueSelect`, …), `selectableValues`. Adding `surveyForms` to the query makes the whole response fail with no `data`. `<org>` and `<uuid>` come from `jobs.ashbyhq.com/<org>/<uuid>`. To list an organization's postings (no questions): `GET https://api.ashbyhq.com/posting-api/job-board/<org>`. |
| **Greenhouse** | `GET https://boards-api.greenhouse.io/v1/boards/<board>/jobs/<id>?questions=true` | Returns `questions`, `location_questions`, `demographic_questions` and `compliance` (EEO). Use this US host for `job-boards.eu.greenhouse.io` boards too; `boards-api.eu.greenhouse.io` does not resolve. `fields[].type` is `input_text`, `textarea`, `input_file`, `multi_value_single_select`, … |
| **Lever** | `GET https://jobs.lever.co/<org>/<id>/apply` (HTML) | Custom questions sit in `<input type="hidden" value="{&quot;createdAt…" name="cards[<id>][baseTemplate]">`. `value` comes **before** `name`, so a pattern that expects `name=… value=…` finds nothing. HTML-unescape the value and parse it as JSON: `text` is the card's text, `fields[]` holds `text`, `type`, `required`, `options`. When a card has one field and its `text` is a question, that card text is the question and the field text is its instructions; otherwise the card text is a section heading. Standard fields (resume, name, links) are `application-label` divs; EEO fields are `name="eeo[…]"`. |
| **Tally** | `GET https://tally.so/r/<id>` (HTML) | `<script id="__NEXT_DATA__">` → `props.pageProps.blocks`. A `TITLE`/`LABEL` block is the question; the input blocks after it share a `groupUuid` and carry `payload.isRequired`. Labels can be rich-text JSON (`[["text"]]`). |
| **Google Forms** | `GET <form url>` (HTML) | `FB_PUBLIC_LOAD_DATA_ = [...]`; items are at `[1][1]`: `[id, title, description, typeCode, [[entryId, options, required]]]`. Type codes: 0 short text, 1 paragraph, 2 multiple choice, 3 dropdown, 4 checkboxes, 5 scale, 7 grid, 9 date, 10 time, 13 file upload; 6/8/11/12 are layout. A form with a **file upload returns 401**: it needs a Google sign-in, so count it as not readable. |
| **Jotform** | `GET https://form.jotform.com/<id>` (HTML) | `<li class="form-line" data-type="control_…">` with a `<label>`; required shows as `jf-required` / `validate[required`. Skip `control_head`, `control_text` and `calculation` fields. |

## Needs a rendered page (browser automation)

These render the form client-side. Load the page in a browser you drive and read the form's
text; opening an apply form is fine, submitting it is not.

- **Teamtailor:** the job page has a "Join"/"Apply" button that opens the form in a modal;
  click it, then read the `form`. `/applications/new` 404s.
- **Rippling:** `https://ats.rippling.com/<locale>/<org>/jobs/<id>/apply`.
- **Gusto:** `https://jobs.gusto.com/postings/<slug>/applicants/new`. Plain HTTP gets a 403.
- **Polymer, Fillout, NoteForms, Notion forms, custom React apps:** the posting URL itself.
  Required markers often show as `*` or "(required)" in the text; otherwise record them as
  unknown.

## Not readable: say so, don't work around it

- **Airtable forms** (`airtable.com/app…/pag…/form`, `airtable.com/shr…`): the fields load by
  XHR after the page shell, and some organizations' browser policy blocks airtable.com. Count
  them as not readable.
- **Workday, Google careers, Microsoft careers, USAJOBS, SuccessFactors-style portals:** they
  need a candidate account or a sign-in before the questions appear.
- **"Apply by email" or a PDF job description:** there is no form.

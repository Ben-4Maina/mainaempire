# Maina Empire prospect research import

Use this CSV template to import up to 500 researched businesses per file (maximum 1 MB).

Required columns:
- `organization`: business or organisation name
- `division`: exactly one of Maina-AI, Vanguard Logistics, Marketing, Subsidiary Portfolio
- `source_url`: public source page supporting the business record

Optional columns:
- `email`, `contact_name`, `website`, `location`, `research_notes`

Important safeguards:
- Imported records always receive `UNKNOWN` marketing permission.
- A public email address is not proof of consent to direct marketing.
- Duplicate email addresses and duplicate organisation/division records are skipped.
- Do not import sensitive personal data or contact details collected in breach of a site's terms.
- Email drafts are internal only. The app does not send email.
- Record valid permission and evidence before preparing a marketing email draft.
- Honour opt-outs and keep a suppression record.

The importer is a data-ingestion workflow, not an internet search scraper. Connect a lawful, documented business-data provider before automating discovery.

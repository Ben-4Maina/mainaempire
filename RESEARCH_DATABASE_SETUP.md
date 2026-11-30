# Vanman Research Database Setup

## Purpose
The research vault stores AI research, reports, prompts, analysis, business intelligence, internal documents, meeting notes and other reusable group knowledge. It is separate from the primary customer and operations database.

## Provision a separate database
1. In Render, create a **new PostgreSQL database** dedicated to Vanman research. Do not use the existing primary database.
2. Copy the new database's **internal connection URL** for services in the same Render region. Keep it private.
3. In the Vanman web service environment, add:
   - Key: `VANMAN_RESEARCH_DATABASE_URL`
   - Value: the new research database's connection URL
4. Save and restart/redeploy the web service.
5. Sign in as a Vanman administrator and open **Research vault** from the dashboard.

The application creates only the `vanman_research_records` table in the configured research database. It does not create a database instance, alter the primary database, or fall back to the primary database if this setting is missing.

## Stored record fields
- Record type: AI research, report, prompt, analysis, document, business intelligence, meeting note or other.
- Division: group, Maina-AI, Marketing, Vanguard Logistics, subsidiary portfolio, finance, operations or legal.
- Title, text content, optional source reference, tags, author and timestamp.

## Security and operational notes
- The initial vault is administrator-only.
- Do not store passwords, API keys, OAuth tokens, private keys, payment credentials or customer secrets as research content.
- The UI accepts text records up to 200,000 characters; this is not a binary file/document upload service.
- Keep a separate backup and retention policy for this database. Test restoration before relying on it.
- Use a managed database with backups and access controls appropriate for production.
- Database provisioning, billing, connection configuration and live connectivity are separate deployment steps; merging this code alone does not provision or connect the database.
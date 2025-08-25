# SaaS Chatbot Platform – Data Model Specification

## 1. Purpose and Scope

This document explains the logical and physical data model for the multi‑tenant SaaS chatbot platform. It complements the ERD/DBML code you can import into tools such as **dbdiagram.io**. The goal is to describe **why** each entity exists, its key attributes, and how everything fits together so that engineers, product owners, and database administrators share a common understanding before implementation.

## 2. High‑Level Architecture

```
Platform Admins  ─┐                       ┌─>  Chatbots ─┐
                  │                       │             │
                  └─>  Organizations  ────┼─>  DataSources
                                          │
Visitors ──┐                               └─>  Conversations ─> Messages
           │                                            │
           └─> Leads & Appointments <──── Integrations ─┘
```

* **Platform Admins** operate the entire SaaS.
* **Organizations** (tenants) log in directly and manage their own chatbots.
* Each **Chatbot** may ingest multiple **Data Sources**.
* **Visitors** open **Conversations** that hold **Messages**.
* Daily roll‑ups live in **Stats Daily** for fast dashboards.
* External systems (HubSpot, Calendly, etc.) are abstracted by **Integrations**, feeding **Leads** and **Appointments**.

## 3. Account & Tenancy Layer

### 3.1 `platform_admins`

| Field          | Type           | Notes                    |
| -------------- | -------------- | ------------------------ |
| id             | int PK         | Auto‑increment identity. |
| name           | varchar        | Human‑readable name.     |
| email          | varchar UNIQUE | Login credential.        |
| password\_hash | varchar        | Argon2 / bcrypt hash.    |
| created\_at    | timestamptz    | Audit trail.             |

> **Responsibility:** Full control over all tenants, chatbot data, and billing settings.

### 3.2 `organizations`

| Field           | Type           | Notes                                                            |
| --------------- | -------------- | ---------------------------------------------------------------- |
| id              | int PK         | Tenant identifier (used as FK almost everywhere).                |
| name            | varchar        | Display name (brand).                                            |
| email           | varchar UNIQUE | *Single‑user* login for the org (simplifies auth first release). |
| password\_hash  | varchar        | Secure password hash.                                            |
| plan\_tier      | varchar        | `free`, `pro`, `enterprise` — drives feature flags & quotas.     |
| created\_at     | timestamptz    | Account creation date.                                           |
| trial\_ends\_at | timestamptz    | Free‑trial cut‑off.                                              |

> **Multi‑tenancy rule:** Every business object below this layer carries `organization_id` to guarantee data isolation.

## 4. Chatbot Core

### 4.1 `chatbots`

Represents a single conversational agent owned by an organization.

| Field                     | Type                   | Purpose                                 |
| ------------------------- | ---------------------- | --------------------------------------- |
| id                        | int PK                 |                                         |
| organization\_id          | int FK → organizations | Ownership.                              |
| name                      | varchar                | Public‑facing label (e.g. “Sales Bot”). |
| system\_prompt            | text                   | Base prompt / behaviour instructions.   |
| conversation\_limit       | int                    | Quota enforcement per billing tier.     |
| created\_at / updated\_at | timestamptz            | Change tracking.                        |

### 4.2 `data_sources`

Defines what the bot is allowed to learn from.

| Field        | Type               | Notes                                 |
| ------------ | ------------------ | ------------------------------------- |
| id           | int PK             |                                       |
| chatbot\_id  | int FK → chatbots  |                                       |
| source\_type | `source_type_enum` | `url`, `pdf`, `docx`, …               |
| location     | text               | URL, file path, Google Drive id, etc. |
| last\_synced | timestamptz        | For incremental refresh jobs.         |

## 5. Visitor Interactions

### 5.1 `visitors`

Anonymous website visitors tracked via cookie or session id.

| Field            | Type               |                        |
| ---------------- | ------------------ | ---------------------- |
| id               | int PK             |                        |
| organization\_id | FK → organizations |                        |
| anon\_id         | varchar            | UUID stored in cookie. |
| ip\_address      | inet               |                        |
| first\_seen\_at  | timestamptz        |                        |

### 5.2 `conversations`

Conversation session metadata.

| Field                   | Description                                     |
| ----------------------- | ----------------------------------------------- |
| chatbot\_id             | Which bot handled it.                           |
| visitor\_id             | Initiator.                                      |
| started\_at / ended\_at | Boundaries.                                     |
| abandoned               | TRUE if visitor dropped before bot reply.       |
| duration                | Derived `ended_at - started_at`.                |
| business\_value         | Numeric score (\$ saved, pipeline value, etc.). |

### 5.3 `messages`

Stores each turn of dialogue. `sender_enum` distinguishes `visitor` vs `bot`.

## 6. Analytics Layer

### 6.1 `stats_daily`

Pre‑aggregated snapshots per chatbot & day to power the dashboard efficiently.

* `conversations_total` — life‑to‑date.
* `conversations_24h` — rolling daily count.
* `engagement_pct` — (non‑abandoned ÷ total) × 100.
* `cost_saved`, `avg_duration`, `abandonment_pct` — key KPIs.

> **Tip:** Populate via nightly job or streaming update depending on traffic.

## 7. Integrations and External Outputs

### 7.1 `integrations`

Stores OAuth tokens / API keys in `config_blob` (encrypted at rest).

| provider\_enum | Use‑case                            |
| -------------- | ----------------------------------- |
| `hubspot`      | Push form conversions to CRM.       |
| `calendly`     | Real‑time meeting scheduling slots. |

### 7.2 `leads`

A visitor who filled the lead form or qualified during chat.

### 7.3 `appointments`

Calendly booking resulting from the chat.

## 8. Enumerations

```text
source_type_enum  : url | pdf | docx | site_crawl | manual
provider_enum     : hubspot | calendly
sender_enum       : visitor | bot
appt_status_enum  : scheduled | rescheduled | canceled
```

## 9. ERD / DBML Reference

Visit the link below to see ERD.
```ERD LINK
https://dbdiagram.io/d/685294fdf039ec6d36c69f0d
```

## 10. Extension Ideas

* **Sub‑Users & Roles** — add a `users` table with RBAC once customer demand grows.
* **Custom Metrics** — allow organizations to define calculated KPIs.
* **Webhooks & Events** — stream conversation events to customer data platforms.
* **GDPR Tools** — visitor PII deletion requests cascade across tables.

## 11. Security & Compliance Notes

1. **Row‑Level Isolation**: Always filter by `organization_id` in queries / ORMs.
2. **PII Encryption**: `config_blob`, `email`, `phone` should be encrypted at rest.
3. **Rate Limits**: Throttle message insertion per conversation to mitigate abuse.
4. **Audit Logging**: Track admin actions on `chatbots`, `data_sources`, and `integrations`.

---

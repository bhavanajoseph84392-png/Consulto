# Consulto — Project Plan & Workflow

This document explains the Consulto project plan in simple language, based on **Doc 0 (How Day 1 Works)**.

---

## 1. End-to-End Project Flowchart

```mermaid
flowchart TD
    A["1. Email Arrives"] --> B["2. Classify Email (AI + Code Fallback)"]
    B --> C["3. Match or Create Lead (Email -> Phone -> Company + Name)"]
    C --> D["4. Meeting Held (Zoom + Fathom Transcripts)"]
    D --> E["5. Extract & Merge Points (Flag Budget Clashes & Missing Speakers)"]
    E --> F["6. Draft Scope of Work (6 Sections)"]
    F --> G["7. Sales Lock + Tech Lock (409 on Conflict)"]
    G --> H["8. Estimate & Proposal (Check Discount Limit)"]
    H -->|Within Limit| I["9. Human Approval"]
    H -->|Over Limit| J["Pending Admin Approval"]
    J --> I
    I --> K["10. Follow-ups (1, 3, 5 Days; Stop on Reply or Do Not Email)"]
    I --> L["11. Team Edits Saved as Lessons (AI Improves Next Draft)"]
```

---

## 2. How the Workflow Runs (Step by Step)

```mermaid
sequenceDiagram
    participant Client
    participant Team as Team (Admin / Sales / Tech / PM)
    participant API as Consulto API
    participant DB as PostgreSQL (RLS)

    Client->>API: Sends email or joins meeting
    API->>DB: Save email (dedupe by message_id) & match lead
    Team->>API: Upload Zoom/Fathom transcripts
    API->>DB: Merge points & flag budget clashes
    Team->>API: Edit Scope of Work (role-based) & apply Sales/Tech locks
    Team->>API: Create Estimate & check discount limit
    API->>DB: Route over-limit discounts to Admin approval
    Team->>API: Approve & schedule 1/3/5-day follow-ups
    Client-->>API: Replies (even from alternate email)
    API->>DB: Cancel scheduled follow-ups immediately
```

---

## 3. Simple Summary of Each Stage

1. **People & Security:** Each agency has its own isolated data (Row-Level Security). Integration tokens are encrypted, and invitations are single-use.
2. **Leads & Inbox:** Incoming emails are deduplicated by `message_id`, matched to existing leads (email → phone → company + name), and classified.
3. **Meetings & Transcripts:** Zoom and Fathom transcripts are merged without losing points; missing speakers and budget clashes are flagged for Admin review.
4. **Scope of Work:** Six sections are edited by the right roles, versioned, and protected by Sales and Tech locks.
5. **Estimates & Proposals:** Prices use agency rules; discounts above the limit require Admin approval and are never auto-sent.
6. **Follow-ups:** Scheduled at 1, 3, and 5 days (test mode only) and stop immediately when the client replies or opts out.
7. **Lessons:** Team corrections are saved so the AI makes fewer mistakes on future drafts.

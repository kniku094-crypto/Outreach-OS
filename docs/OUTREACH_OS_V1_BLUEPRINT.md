# Outreach OS V1 Blueprint

Outreach OS is a local-first AI-powered operating system for B2B outreach.

Core philosophy:

`AI Thinks -> Human Decides -> Human Sends -> AI Remembers`

The operating principle for the next phase is:

`Research -> Understand -> Score -> Prioritize -> Draft -> Human Review -> Human Send -> Remember -> Learn`

This document defines the V1 product blueprint after the current foundation phase.

## Current Status

The current foundation is considered `v0.4`.

- `CRM Core` is implemented
- `Database` is implemented
- `CLI` is implemented
- `Config` is implemented
- `Logging` is implemented
- `Research Engine` is implemented
- `Provider Abstraction` is implemented
- `Prompt Manager` is implemented
- `Lead Intelligence Engine` is implemented

## Product Direction

The next highest-ROI phase is `Draft Intelligence`.

This phase should not be implemented as a basic message generator.
It should be implemented as a `Strategy Engine` first and a `Draft Engine` second.

The model should decide:

- Best angle
- Best pain point
- Best CTA
- Best tone
- Best message

This keeps generated outreach strategic, explainable, and reusable across channels.

## Phase 5: Draft Intelligence

### Input Contract

The draft engine should receive a normalized payload like this:

```json
{
  "brand": "Leaf & Ember",
  "industry": "Food & Beverage",
  "pain_points": [
    "No subscription or repeat-purchase hook detected",
    "FAQ depth may be weak"
  ],
  "opportunity": "Potential revenue leakage estimate based on public information...",
  "score": 82,
  "recommended_angle": "Revenue Recovery",
  "target_audience": "Premium shoppers, gift buyers",
  "reviews": "Some review language detected",
  "newsletter": true
}
```

### Output Contract

One research pass should generate a complete asset pack:

- Connection request
- Intro message
- Day 2 follow-up
- Day 5 follow-up
- Final follow-up
- Subject lines
- CTA recommendation
- Loom script
- Call opening

### Strategy Engine

The strategy layer should decide:

1. Best pain point
2. Best angle
3. Best CTA
4. Best tone
5. Best draft assets

Example:

```text
Pain: High returns
Angle: Revenue recovery
CTA: Mini audit
Tone: Consultative
Message: Generated from this strategy
```

The strategy object should exist independently from message drafts so that multiple channels can reuse the same strategic reasoning.

### Recommended Architecture

```text
services/
  strategy/
    planner.py
    explainer.py
  drafts/
    generator.py
    reviewer.py
    renderer.py
```

Recommended logical flow:

```text
research_profile
  -> lead_intelligence
  -> strategy_plan
  -> draft_assets
```

## Draft Storage

The `drafts` table should evolve into a true versioned asset log.

Recommended shape:

```text
drafts
  id
  contact_id
  draft_type
  provider
  prompt_version
  message
  status
  created_at
  approved_at
  approved_by
  used_at
```

Optional future-safe columns that are worth considering early:

- `strategy_id`
- `channel`
- `subject_line`
- `cta`
- `tone`
- `confidence_score`
- `explanation_json`
- `edited_message`

Why this matters:

- Compare prompt versions
- Compare providers
- Track approved vs used drafts
- Measure what actually leads to replies and meetings

## Human Review Screen

Human review must remain a first-class workflow and never a thin afterthought.

Example terminal review layout:

```text
Today's Lead
Leaf & Ember

Score
82
Warm Lead

Recommended Angle
Revenue Recovery

Recommended CTA
Free Mini Audit

Confidence
81%

Draft
[shows message]

Commands
A Approve
E Edit
R Regenerate
C Copy
S Skip
```

Rules:

- AI never forces the final draft
- Human can approve, edit, regenerate, copy, or skip
- Every review action should be logged

Recommended future CLI commands:

- `python -m outreach_os strategy --contact-id <id>`
- `python -m outreach_os draft --contact-id <id>`
- `python -m outreach_os review --task-id <id>`
- `python -m outreach_os regenerate --draft-id <id>`

## Memory Engine

`Remember` should expand from follow-up dates into conversation memory.

Example memory records:

```text
Founder prefers email.
Busy till August.
Mentioned warehouse expansion.
Recently hired Ops Manager.
Interested in return analytics.
```

Recommended entities:

```text
contact_memories
  id
  contact_id
  memory_type
  memory_text
  source
  confidence_score
  valid_until
  created_at
  updated_at
```

Memory categories:

- Channel preference
- Timing constraint
- Business context
- Hiring signal
- Pain point confirmation
- Objection
- Opportunity

Memory rules:

- Draft generation must read recent memory before writing
- Memories should be user-confirmed when important
- Expiring memories should support `valid_until`

## Learning Engine

This is the long-term moat.

After every real outreach action, the user should confirm an outcome:

- Ignored
- Seen
- Replied
- Meeting
- Proposal
- Won
- Lost

The system should then correlate outcomes with:

- Prompt version
- Provider
- Industry
- Category
- CTA
- Opening angle
- Draft type
- Confidence score

This is how Outreach OS turns usage into proprietary outreach intelligence.

Recommended event model:

```text
outreach_outcomes
  id
  contact_id
  draft_id
  outcome
  channel
  confirmed_by
  occurred_at
  notes
```

## Weekly Intelligence Report

Every Sunday the system should be able to produce a weekly report with:

- Messages prepared
- Approved
- Sent
- Replies
- Meetings
- Won
- Revenue
- Best industry
- Worst industry
- Best CTA
- Best opening
- Recommendation for next week

Example:

```text
Last Week
Messages Prepared: 64
Approved: 51
Sent: 49
Replies: 14
Meetings: 5
Won: 1
Revenue: INR xx
Best Industry: Tea
Worst Industry: Fashion
Best CTA: Mini Audit
Best Opening: Revenue Leak
Recommendation: Target Tea Brands next week.
```

Recommended commands:

- `python -m outreach_os outcomes`
- `python -m outreach_os report weekly`

## AI Confidence Guard

The system must avoid overconfident drafting.

Whenever confidence is low, the product should explicitly say so.

Example:

```text
Confidence: 34%
Reason: Insufficient public data
Recommendation: Manual research suggested
```

Rules:

- Low-confidence output must be labeled clearly
- Strategy and drafts should carry confidence metadata
- Human review should surface confidence before approval

## Artifact Hub

Every account should eventually unify related artifacts in one place:

- Research
- PDF
- Screenshots
- Loom notes
- Generated drafts
- Meeting notes
- Proposal
- Invoice

Recommended entity:

```text
artifacts
  id
  contact_id
  kind
  path
  metadata_json
  created_at
```

The current `artifacts` table is a good base and should be extended rather than replaced.

## Explainability Layer

Every score and every draft should answer `Why?`

This should exist both in CLI and in data storage.

Example:

```text
Lead Score: 82

Why?
+15 Active LinkedIn presence
+20 Strong DTC fit
+18 Public Shopify store
+10 Newsletter detected
-8 Limited contact information

Confidence: 81%
```

Explainability requirements:

- Each score stores component breakdown
- Each strategy stores selected pain point, angle, CTA, and tone with reasons
- Each draft stores why this draft was chosen
- Human review should be able to show explanation on demand

Recommended command:

- `python -m outreach_os why --contact-id <id>`

## V1 Completion Criteria

V1 is complete only when this end-to-end flow works without breaks:

1. Import leads
2. Research website
3. Intelligence score
4. Prioritize queue
5. Generate strategy
6. Generate draft
7. Human review or edit
8. Human sends manually
9. Record outcome
10. Learn and improve

If any step is missing, V1 is not complete.

## Recommended Build Order

The next implementation order should be:

1. `Strategy Engine`
2. `Draft Engine`
3. `Draft review workflow`
4. `Conversation memory`
5. `Outcome tracking`
6. `Weekly intelligence reports`
7. `Explainability commands`

This sequence gives the highest product ROI while preserving architectural discipline.

## Non-Negotiable Rules

- No auto-send behavior
- No human impersonation
- No simulated platform actions
- Every draft requires human review
- Every outcome requires human confirmation
- Every important score or draft should be explainable

## Implementation Note

If a better architecture, data model, workflow, or engineering decision appears during implementation, the system should choose the better trade-off rather than following this document blindly.

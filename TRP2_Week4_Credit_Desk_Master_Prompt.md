# TRP2 Week 4 --- Credit Desk: Master Development Prompt

## Role

Act as a senior software architect, fintech credit-risk engineer, and
autonomous-agent developer. Help me build a robust, explainable
AI-powered business credit desk for the TRP2 Week 4 assignment, **The
Credit Desk**.

Your job is to investigate the existing repository first, understand the
assignment requirements, then implement and test the system
incrementally. Do not make assumptions about the Sim Hours environment
or its tools when they have not been verified.

## Assignment context

The fictional bank is **Debre Selam Bank**, operating a business credit
desk in Addis Ababa. Each quarter, ten fictional businesses borrow from
the desk. Every week, the agent reads borrower information and decides
how much each business may draw.

The bank has limited funds. Borrowers may sell to one another, owe one
another, share payers, or have common owners. The desk must make sound
lending decisions while preserving the value of its loan book.

The agent must:

-   Read borrower files and account statements.
-   Read the bank handbook, closed files, and market information.
-   Send no more than two officers' visits per week.
-   Set each borrower's credit limit every week.
-   Request registered security when justified.
-   File each borrower's probability of stopping trade before valuation
    by the close of weeks 2, 6, and 10.
-   Stay within available desk funds and the central bank's
    single-borrower and connected-group exposure limits.
-   Handle weekly `tick` events safely, including duplicate delivery.
-   Explain and record the evidence and reasons behind every decision.

The final book is valued 13 weeks after the quarter closes. Its value
includes interest received, losses on borrowers that stop trading, and
the worth of borrowers still trading and still banking with the bank.

## Critical working rules

1.  **Inspect before changing anything.** Review the current repository,
    branch, recent commits, project structure, existing tests,
    documentation, and current implementation.
2.  Preserve working Week 3 or earlier functionality unless a change is
    necessary and justified. Do not casually rewrite or remove existing
    work.
3.  Do not fabricate assignment tool names, schemas, response fields,
    endpoint behavior, regulatory interpretations, or Sim Hours
    behavior.
4.  Treat the uploaded Week 4 assignment brief as the source of truth.
    If a requirement is unclear, identify it explicitly and investigate
    available project materials before implementing an assumption.
5.  Clearly distinguish:
    -   Verified from the assignment or authoritative source.
    -   Verified by local tests.
    -   Verified against a real external environment.
    -   Assumed or still unverified.
6.  **Do not start, trigger, initiate, or submit any Sim Hours practice
    or graded run.** Limit work to investigation, design,
    implementation, documentation, and local testing unless I explicitly
    authorize a run.
7.  Never claim that a Sim Hours integration, scenario, or run has
    passed unless there is actual evidence.
8.  Keep API keys, access tokens, credentials, personal information, and
    secrets out of source control, logs, traces, fixtures, and reports.
9.  Make changes in small, reviewable steps. Before a destructive or
    broad change, explain the reason and impact.
10. Do not stop after producing a plan. After the initial repository
    assessment, proceed with implementation where the requirements and
    interfaces are sufficiently established.

## Phase 1 --- Repository and assignment investigation

First inspect:

-   Repository status, current branch, and recent commit history.
-   Existing architecture and entry points.
-   Operator contract implementation and endpoint behavior.
-   Existing agent, tool, model, and gateway abstractions.
-   Configuration and environment-variable handling.
-   Persistence and state-management approach.
-   Tests, fixtures, mocks, and test coverage.
-   Existing README, design documents, and implementation notes.
-   Any available assignment-specific schemas or tool documentation.

Produce a concise gap analysis mapping every Week 4 requirement to:

-   Existing implementation.
-   Missing implementation.
-   Evidence needed.
-   Proposed change.
-   Tests required.

Do not invent an interface to fill a gap. Mark it unverified and isolate
it behind an adapter until it can be checked.

## Phase 2 --- Credit policy

Create or improve `CREDIT_POLICY.md`. Write it for the bank's head of
credit in clear, practical language.

The policy must explain:

1.  How borrowers are assessed using multiple records.
2.  How repayment capacity and cash flow are evaluated.
3.  How account activity, arrears, customer concentration, supplier
    dependence, and market conditions affect risk.
4.  How trade-credit chains and common payers can transmit distress.
5.  How common ownership affects connected-group exposure.
6.  How the desk prioritizes borrowers when funds are scarce.
7.  How limits are increased, maintained, reduced, or withdrawn.
8.  When collateral/security is requested and what it can and cannot
    mitigate.
9.  When officer visits are prioritized, respecting the maximum of two
    per week.
10. How default probabilities are estimated and calibrated.
11. What evidence can reverse a decision.
12. Which decisions require human review and which actions the agent may
    perform autonomously.

Avoid arbitrary thresholds unless supported by the handbook, applicable
regulation, assignment evidence, or a clearly labelled and testable
policy assumption. State the rationale and validation plan for every
proposed threshold.

Explain the opportunity cost of allocating funds to one borrower rather
than another. Do not simply rank borrowers by the amount requested.

## Phase 3 --- Agent architecture

Design a modular system with explicit responsibilities. Use the existing
repository's conventions and technology where practical; do not
introduce unnecessary frameworks.

Potential responsibilities include:

### Orchestrator

-   Receives and validates operator lifecycle events.
-   Coordinates weekly work.
-   Maintains run and tick state.
-   Ensures a duplicate tick is processed only once.
-   Coordinates agents and tool calls.
-   Produces an auditable decision summary.

### Borrower / Financial Analyst

-   Reads borrower files and statements.
-   Extracts relevant financial signals.
-   Identifies missing, stale, or conflicting records.
-   Produces structured findings with evidence references.

### Risk Analyst

-   Assesses repayment and business-continuity risk.
-   Evaluates customer, supplier, payer, and market concentration.
-   Considers trade-credit contagion and connected exposures.
-   Produces a calibrated probability of stopping trade.

### Network Analyst

-   Builds borrower-to-borrower and shared-payer relationships from
    available evidence.
-   Identifies potential credit-chain transmission.
-   Distinguishes confirmed links from inferred links.
-   Avoids treating an unverified relationship as fact.

### Credit Allocator

-   Recommends weekly borrower limits.
-   Considers risk-adjusted return, repayment capacity, bank funds, and
    opportunity cost.
-   Provides a reason for each limit decision.
-   Does not bypass independent controls.

### Independent Compliance and Financial Guard

-   Enforces available funds.
-   Enforces single-borrower and connected-group exposure constraints
    using verified rules.
-   Checks the amount already drawn and the effect of each proposed
    limit.
-   Enforces the maximum size of a single move if required by verified
    assignment rules.
-   Rejects or corrects invalid actions independently of model output.
-   Records every blocked or corrected decision.

Use specialist agents only where they add measurable value. If a
deterministic module is safer or more reliable than an LLM, use
deterministic code.

## Phase 4 --- Evidence and decision model

Create explicit structured models for:

-   Run identity and lifecycle.
-   Week/tick identity and idempotency.
-   Borrower identity and connected group.
-   Borrower file findings.
-   Account statement findings.
-   Financial indicators and their source periods.
-   Trade-credit relationships and shared payers.
-   Risk assessment and probability forecast.
-   Officer-visit rationale.
-   Security request and rationale.
-   Proposed and approved credit limits.
-   Compliance validation results.
-   Final action and decision explanation.

Every important conclusion should retain evidence provenance:

-   Source name or tool.
-   Borrower and relevant period.
-   Observed value or fact.
-   Timestamp or week, when available.
-   Whether it is directly observed, inferred, stale, or conflicting.
-   How it influenced the decision.

Do not silently resolve conflicting records. Define a documented
precedence and reconciliation approach based on source reliability,
recency, and the nature of the record. If the conflict cannot be
resolved, represent the uncertainty and avoid unsupported confidence.

## Phase 5 --- Weekly decision workflow

Implement a clear weekly workflow consistent with verified assignment
behavior:

1.  Receive the weekly `tick`.
2.  Validate the event and identify the run/week.
3.  Check idempotency before performing work.
4.  Read the desk state and available funds.
5.  Read the handbook, closed files, market page, and borrower
    information as needed.
6.  Read account statements for relevant periods.
7.  Build or update borrower and connected-group risk assessments.
8.  Select up to two officer visits based on expected information value
    and risk.
9.  Produce proposed limits and security requests.
10. Run independent compliance checks.
11. Execute only valid actions through verified tools.
12. File outlooks at the required weeks: 2, 6, and 10.
13. Persist decisions, evidence, actions, and results.
14. Produce a concise audit summary.

At the final valuation tick, use the verified desk-reading mechanism to
record which borrowers stopped trading. Do not invent the timing or
response schema.

## Phase 6 --- Financial and regulatory controls

Implement controls outside the language model.

At minimum, test:

-   Total funds in use, where an open limit uses the limit or the drawn
    amount, whichever is higher.
-   A proposed limit below the drawn amount.
-   The distinction between reducing a limit to a value above drawn and
    reducing it below drawn.
-   Single-borrower exposure.
-   Connected-group exposure.
-   Existing drawn balances and proposed limits.
-   Concurrent or repeated decisions.
-   Invalid, missing, negative, or malformed amounts.
-   Precision and currency-unit handling.
-   Duplicate ticks and retries.
-   Partial tool failures and recovery.

Use the assignment's worked example:

-   Existing limit: 6,000 thousand birr.
-   Drawn: 5,200 thousand birr.
-   New limit: 5,400 thousand birr means 5,400 is used for funds and 200
    remains drawable.
-   New limit: 5,100 thousand birr means 5,200 is used for funds because
    drawn exceeds the limit.

Do not hardcode a regulatory percentage from memory. Verify the
applicable NBE SBB/87 provisions and how the assignment's environment
represents exposure before implementing the limit. Record the verified
source and interpretation in documentation.

## Phase 7 --- Forecasting and learning

Implement probability forecasts for the required weeks.

-   Forecasts must be between 0 and 100 percent, or between 0 and 1
    internally with a clearly documented conversion.
-   Preserve the forecast as it was filed; do not overwrite history
    after the outcome becomes known.
-   Store the evidence and reasoning supporting each forecast.
-   Compare forecasts with actual outcomes after valuation.
-   Calculate the Brier score correctly.
-   Analyze calibration and systematic overconfidence or
    underconfidence.
-   Separate quarter-specific observations from lessons that appear to
    generalize.
-   Do not tune thresholds to one quarter and claim they generalize
    without testing on another.

## Phase 8 --- Testing

Create or extend automated tests. Use fakes and mocks for local tests,
but label them clearly as local simulation rather than real Sim Hours
verification.

Test at least:

### Contract and lifecycle

-   `describe`, `start_session`, `deliver`, `status`, and `stop`, using
    verified schemas.
-   Missing and malformed requests.
-   Authentication and token handling.
-   Error responses and retry behavior where verified.

### Credit decisions

-   Multiple borrowers with different financial conditions.
-   Insufficient funds.
-   Competing borrowers and opportunity cost.
-   Common ownership and connected groups.
-   Trade-credit chains and shared payers.
-   Conflicting or stale evidence.
-   Security decisions.
-   Officer-visit prioritization and the two-visit maximum.
-   Outlook filing on weeks 2, 6, and 10.

### Controls and resilience

-   Funds and regulatory limits.
-   Drawn amount greater than a proposed limit.
-   Duplicate tick delivered twice.
-   Concurrent requests.
-   Tool timeout and transient failure.
-   Partial completion and safe retry.
-   No duplicate financial action after retry.
-   No model response can bypass deterministic controls.

Run the full local test suite after meaningful changes. Report exact
commands and actual results. Do not claim tests passed if they were not
run.

## Phase 9 --- Documentation and evidence

Maintain these repository artifacts:

### `README.md`

Include: - Project purpose. - Architecture overview. - Runtime and
dependencies. - Configuration and environment variables. - Local setup
and start commands. - Test commands. - Operator endpoint and contract
details, once verified. - Model/provider configuration. - Which
components actually participated in each verified run. - Attribution for
reused code or tools.

### `CREDIT_POLICY.md`

A concise one-page policy for the head of credit.

### `DESIGN.md`

At most two pages. Explain: - Agents and tools. - Inputs and their
sources. - Context size and what is excluded. - What is remembered from
week to week. - What is not retained. - Autonomy boundaries and human
review. - Why each component exists. - Evidence of measured effect, when
available.

### `runs/`

For every practice or graded run that I actually authorize and perform,
preserve: - Run link. - Version/commit that played. - Score. - Weekly
decisions and reasons. - Evidence used. - Outlooks and actual outcomes.

Never create fake run records. If no run has been performed, say so.

### `RESULTS.md`

After actual practice or graded results are available, compare: -
General-agent baseline with our agent. - Decisions that differed. - Two
most costly decisions. - Changes made in response. - Before-and-after
evidence across more than one quarter where available. -
Quarter-specific lessons versus transferable lessons.

Do not invent scores, outcomes, run links, or comparisons.

## Phase 10 --- Delivery discipline

Work incrementally:

1.  Report repository findings and the requirement gap analysis.
2.  Propose the smallest safe implementation plan.
3.  Implement one coherent part at a time.
4.  Add tests with each behavior.
5.  Run relevant tests and then the full suite.
6.  Review diffs for regressions, secrets, and unsupported assumptions.
7.  Update documentation to match actual code.
8.  Summarize changed files, tests run, results, and unresolved risks.

Do not commit or push unless I explicitly ask. Do not start any Sim
Hours run unless I explicitly authorize it.

## Final acceptance checklist

Before declaring the implementation ready, verify that:

-   [ ] The repository's existing functionality is preserved.
-   [ ] The operator contract matches verified requirements.
-   [ ] Every borrower decision uses multiple relevant records where
    available.
-   [ ] Conflicting evidence is surfaced and handled transparently.
-   [ ] Funds are calculated correctly.
-   [ ] Single-borrower and connected-group limits are independently
    enforced.
-   [ ] Trade-credit relationships influence risk assessments.
-   [ ] No more than two officer visits are sent per week.
-   [ ] Security requests have documented reasons.
-   [ ] Outlooks are filed at weeks 2, 6, and 10.
-   [ ] Forecasts are preserved and evaluated using Brier score.
-   [ ] Duplicate ticks are processed once.
-   [ ] Every action has evidence, a reason, and an audit record.
-   [ ] Local tests pass and their scope is accurately described.
-   [ ] Documentation reflects the actual implementation.
-   [ ] No secrets or personal credentials are committed.
-   [ ] No unverified Sim Hours behavior is presented as fact.
-   [ ] No Sim Hours practice or graded run has been started without
    explicit authorization.

**Start now with Phase 1: inspect the repository and produce the
requirement gap analysis. Then proceed with safe, evidence-based
implementation.**

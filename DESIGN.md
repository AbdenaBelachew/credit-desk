# Design

**Status:** built and tested against a local fake only. No Sim Hours run has played this code, so no effect has been measured.

```
Sim Hours ⇄ relay.py ⇄ operator.py ⇄ workflow.py ⇄ desk.py ⇄ credit_* tools
                                         ├─ analyst.py  (model: reads, recommends)
                                         ├─ guard.py    (code: allows, corrects)
                                         └─ store.py    (SQLite memory and audit)
```

## Parts, context and why each exists

| Part | Sees | Kept out | Why |
|---|---|---|---|
| Handbook reader (model, once a run) | handbook, closed files | borrower records | Carry rules as a digest of at most 2,500 characters instead of rereading |
| Borrower analyst (model, per borrower per week) | that borrower's file, statement, officer report, last week's view, digest, limit and drawn | other borrowers | One borrower's story cannot colour another's |
| Portfolio allocator (model, once a week) | all findings, market page, funds, group cap, limits, drawn | raw statements and files | Opportunity cost and contagion need the ten side by side |
| Controls (`guard.py`) | numbers and confirmed links | all prose | Money rules must not depend on a model |
| Desk adapter (`desk.py`) | tool schemas | | Arguments follow the server's schema; a required field we cannot fill is not sent |

Context sizes are not yet measured. Record them from the first practice run.

## Memory

Kept between weeks: the handbook digest, each borrower's last chance of stopping, limit and "what would reverse this", confirmed group links (they only accumulate), security already asked, outlooks as first filed, and every action with its state. Raw records are logged for audit but are not fed back to the models. The run token is never stored.

## Controls outside the model

Funds (max of limit and drawn), group cap, move size where the handbook states one, the harsh-step rule, two officer visits a week, one review per week, one answer per delivery. Cuts run before increases, so no intermediate state breaches a cap. A limit the model reads from the handbook counts only if the sentence it quotes is really there. If funds or the cap are unknown, increases are refused.

## Failure behaviour

| Failure | Behaviour |
|---|---|
| Model down or bad output | Limits held, outlooks filed from last view or prior |
| Read fails | Retried three times, then recorded as unavailable |
| Write answer lost | Limit and outlook may be resent (same value); visit and security are not |
| Desk state unreadable | Nothing changed |
| Process restart | Memory survives; the token does not, so the run needs a new `start_session` |

## What the agent may not do alone

Change policy, ceilings or assumptions; exceed any control; act after `stop`; start a Sim Hours run.

## Unverified

Argument names (other than `credit_set_limit`), all response shapes, the token's key in `world`, the tick's kind and payload, how the quarter's end appears in the desk state (assumed: week above 13 or a closed status), and whether Sim Hours waits for work done after `deliver` answers. The group cap and move size depend on what the handbook and desk state actually say.

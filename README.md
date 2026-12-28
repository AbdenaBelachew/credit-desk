# Credit desk (TRP2 Week 4)

An operator agent that runs Debre Selam Bank's business credit desk for a quarter. See [CREDIT_POLICY.md](CREDIT_POLICY.md) and [DESIGN.md](DESIGN.md).

**Status:** local tests only. No Sim Hours practice or graded run has been made with this code.

## Requirements

Python 3.11 or later (developed on 3.14). No third-party packages.

## Configure

Copy `.env.example` to `.env` and fill it in. `.env` is ignored by git.

## Run

```
py -m credit_desk run              # connect to the relay and wait for Sim Hours
py -m credit_desk export RUN_ID    # save a run's records, decisions and actions to runs/
```

Register or reuse an endpoint with contract `operator@1.0.0`, transport `relay`, under My agents → Endpoints. Only one program may poll a relay key, so stop any other agent using it. Then pass Check health and Check contract before starting a run.

## Test

```
py -m unittest -v
```

These use a fake desk with invented response shapes. They check our controls and resilience, not Sim Hours behaviour.

## Model

Any OpenAI-compatible chat completions endpoint that supports JSON output, set by the three `CREDIT_DESK_MODEL*` variables. Without one the desk holds limits and files the prior.

## Reused work

The relay loop and the `describe`, `deliver` and `status` reply shapes follow my own Week 3 operator agent and the Sim Hours endpoint contracts document. The code here is a new, smaller implementation.

## Sources

NBE Large Exposures Directive SBB/87/2024 (Art. 2.5, 4.1, 6, 7). Brier 1950.

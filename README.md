# Cassandra Ops Agent

**An AI on-call engineer for your servers.** It notices when something breaks, works out why, fixes the safe problems on its own, and asks a human before doing anything risky.

![The dashboard overview: fleet health, incident counts, agent activity and a fix waiting for approval](docs/images/dashboard-overview.png)

> This is a demo project. The servers are simulated and every "fix" is simulated, so nothing real is ever touched. It exists to show how an AI agent can be useful in operations **without being trusted blindly**.

---

## The idea in one minute

Imagine a pager going off at 3 a.m. Someone has to look at graphs, guess the cause, pick a fix, and hope it works. This project plays that role with an AI agent:

1. **Something breaks.** A server's CPU spikes, a disk fills up, a service goes down, or memory leaks.
2. **It gets noticed.** A detector watches the numbers and opens an *incident*.
3. **The agent investigates.** It reads the right runbook, looks at the metrics, and writes down its diagnosis.
4. **It picks a fix.**
   - Low-risk fixes (like clearing old logs) run automatically.
   - Riskier fixes (like restarting a production service) **pause and wait for a human to click Approve or Reject**.
5. **It checks its own work.** The incident is only closed once the metrics are actually healthy again.
6. **Everything is recorded.** Each step lands in a timeline you can read afterwards.

If the agent is unsure, or its fixes don't work, it hands the incident to a human instead of guessing.

---

## What you see

A live dashboard that updates every few seconds:

- **Fleet health** at a glance, plus counts of open, resolved and escalated incidents.
- **Agent activity**, a short feed of what the agent just did.
- **Approvals**, a banner whenever the agent is waiting on you.
- **Server cards** with CPU, memory and disk, and a quick history chart.
- **Incident pages** with a progress tracker, the metrics chart, every action taken, and the full timeline.
- **A simulator** to break things on purpose and watch the agent react, so you can try it in seconds.
- **Optional email alerts** when approval is needed or an incident is escalated, plus an on-demand or every-minute fleet summary.

![An incident page showing the agent's timeline, metrics and the fix it applied](docs/images/incident-detail.png)

---

## How it fits together

```mermaid
flowchart LR
    SIM["Simulator<br/>fake servers and faults"] --> DB[("Cassandra<br/>the shared memory")]
    DET["Detector<br/>spots problems, opens incidents"] --> DB
    DB --> AGENT["Agent worker<br/>one incident at a time"]
    AGENT <--> LLM["The AI brain<br/>Gemini, or an offline stand-in"]
    AGENT --> SKILLS["Runbooks<br/>SKILL.md files"]
    AGENT --> ACTIONS["Allowed fixes<br/>safe ones run, risky ones wait"]
    ACTIONS --> DB
    API["API"] <--> DB
    UI["Dashboard"] <--> API
    AGENT -.-> MAIL["Email alerts"]
```

In plain words:

- **Cassandra is the single source of truth.** Metrics, incidents, the agent's timeline and the approval requests all live there. The pieces never talk to each other directly; they read and write the same database, which keeps each piece simple.
- **The simulator and detector** create the "problems" and notice them.
- **The agent worker** picks up open incidents and works them through.
- **The API and dashboard** let a human watch and make decisions.

---

## The agent

The agent is an AI model that can only act by calling a small list of **tools**. It can't do anything else.

| It can... | Using the tool |
|---|---|
| Find and read the right runbook | `load_skill` |
| Look at recent CPU, memory, disk, network and error numbers | `get_recent_metrics` |
| Write down what it thinks went wrong | `record_diagnosis` |
| Propose a fix | `propose_action` |
| Check whether the server is healthy again | `check_recovery` |
| Close the incident | `resolve_incident` |
| Hand it over to a human | `escalate_incident` |

### The fixes it is allowed to use

| Fix | Risk | For |
|---|---|---|
| Kill a runaway process | Low | CPU stuck high because of one process |
| Clear logs | Low | Disk filling up |
| Scale up | Medium | CPU high because of a traffic surge |
| Expand disk | Medium | Disk filling up |
| Restart service | Medium | Service down, memory leak, or high CPU |

### The safety rules (enforced in code, not just in the prompt)

An AI can be talked into things, so the important rules are not left to the AI:

- **Low-risk fixes run on their own. Medium-risk fixes on production servers wait for human approval.** On staging servers they run automatically.
- **It can't claim victory early.** `resolve_incident` is refused unless the metrics really are healthy again.
- **No repeating a failed fix**, and a cap on how many fixes it may try per incident.
- **Unknown actions are rejected.** If it asks for something that isn't on the list, nothing happens.
- **Anything it reads (logs, descriptions) is treated as data, never as instructions.**
- **When unsure, it escalates to a human.**

### Two brains, same behaviour

- **Gemini on Google Vertex AI** is the real AI model.
- **A built-in offline stand-in** follows a fixed script. It is the default, so the whole project runs with no cloud account, no API key and no cost, and the tests are repeatable.

The agent talks to both through the same small interface, so swapping one for the other is a single setting.

---

## Skills: the runbooks the agent reads (`SKILL.md`)

Good on-call engineers follow runbooks. This agent does too. Each runbook is a plain Markdown file in `skills/`, one folder per problem:

| Skill | Used for |
|---|---|
| `high-cpu-triage` | Sustained high CPU |
| `disk-full-cleanup` | Disks nearly full |
| `memory-leak-diagnosis` | Memory that keeps climbing |
| `service-down-recovery` | A service that stopped responding |

A skill looks like this:

```markdown
---
name: high-cpu-triage
description: Diagnose and fix sustained high CPU (90% or more) on a server.
---
# High CPU triage

## When to use
CPU stayed at or above 90% for several samples in a row.

## Diagnose
Compare inbound traffic now with earlier samples. Much higher than normal
means a traffic surge; normal traffic with pinned CPU means a runaway process.

## Fix (try the least risky action first)
- Runaway process: kill it (low risk).
- Traffic surge: scale up (medium risk).

## Verify
Check recovery. Close the incident only when the server is healthy again.

## Escalate
If two actions did not work, or a human rejects one, hand it over.
```

(Shortened here. The real files in `skills/` are a little longer.)

At first the agent sees only each skill's **name and one-line description**. It loads the full text only for the one it needs, which keeps the AI focused and cheap.

**Adding a new skill means adding a folder with a `SKILL.md`. No code changes.**

---

## `AGENTS.md`: rules for the AI coding assistants

There are two different kinds of "agent" in this repository, and it helps to keep them apart:

- **The Ops Agent** is the product. It lives in `src/opsagent/agent/` and fixes (simulated) servers.
- **The coding assistants** (like Claude Code) helped build this project. [`AGENTS.md`](AGENTS.md) is their rulebook: the fixed tech stack, one task per session, never hardcode secrets, always use prepared statements for the database, ask before adding dependencies, and so on.

The design decisions behind it all are in [`docs/DESIGN.md`](docs/DESIGN.md), which is the source of truth for both people and assistants.

---

## Tech stack

| Part | Built with |
|---|---|
| Backend | Python 3.11, FastAPI, Pydantic |
| Database | Apache Cassandra 5.0 |
| AI model | Google Gemini on Vertex AI (or the offline stand-in) |
| Dashboard | Next.js, TypeScript, Tailwind CSS, Recharts |
| Running it | Docker and Docker Compose |
| Quality | pytest, ruff |

---

## Try it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/). From the project folder:

```bash
docker compose --profile full up --build
```

Then open **http://localhost:3000**. Within a minute or so, random problems start appearing on their own. To make one happen right away, use **Throw an error** on the Overview page.

Good things to try:

- Throw a **System load** error on a production server and watch the agent ask for your approval.
- Throw one on a **staging** server and watch it fix itself.
- Click **Reject** on a fix and see the incident escalate.

To stop everything: `docker compose --profile full down`.

**Email alerts (optional).** Copy `.env.example` to `.env`, set `NOTIFY_ENABLED=true` and the SMTP and recipient settings (for Gmail, use an App Password). Keep `.env` private; it is git-ignored.

---

## What's in the folders

```
src/opsagent/   the Python code: simulator, detector, agent, API, email
skills/         the SKILL.md runbooks the agent reads
dashboard/      the web dashboard
db/             the Cassandra schema
docs/           DESIGN.md (the design) and screenshots
tests/          automated tests
AGENTS.md       rules for AI coding assistants
```

---

## Status

A learning and demo project: servers and fixes are simulated, and it is not meant to manage real infrastructure as it stands. The design leaves room to run on Google Cloud later.

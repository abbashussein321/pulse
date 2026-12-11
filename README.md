# Pulse

A lightweight uptime and availability monitor. Checks a configurable list of endpoints on a schedule, records every result with a timestamp, and alerts on state changes rather than on every failure.

Built to understand monitoring by building it rather than only configuring it.

**Status:** in active development. See [Roadmap](#roadmap).

---

## Why

Monitoring tools are easy to use and hard to reason about. Scheduling, storage, state tracking, alerting, deployment — each is a layer it's possible to depend on for years without ever seeing inside. This is a small version of all of them, built end to end, so none of it stays a black box.

It's deliberately small. The interesting part isn't the feature list, it's the design decisions.

---

## What it does

- Checks each configured endpoint and records the HTTP status code and response time
- Distinguishes between two different kinds of failure: an endpoint that responds badly (4xx/5xx) and one that doesn't respond at all (DNS failure, connection refused, timeout)
- Persists every check to SQLite with a UTC timestamp, so uptime can be calculated over time rather than just observed in the moment
- Alerts only on **state transitions** — up to down, down to up — not on every failed check
- Keeps the list of monitored endpoints in configuration, separate from the code

---

## Design decisions

These are the parts worth explaining.

### Alert on state change, not on state

A monitor that alerts every five minutes during an outage gets muted within the hour, and then it catches nothing. Pulse notifies when a site changes state and stays quiet while the state is unchanged. One message when it breaks, one when it recovers.

This is the single most important design choice in the project.

### The monitor has to be more reliable than what it monitors

The first version crashed whenever an endpoint was genuinely unreachable — the exact situation monitoring exists for. Every check is now wrapped so that a failure is *recorded as a result* rather than ending the process. A monitor that dies silently is worse than no monitor, because you trust it.

### Configuration separated from code

Monitored endpoints live in `sites.json`. Adding or removing a site needs no code change, no review and no redeployment.

### Parameterised SQL throughout

All values are passed to SQLite as query parameters rather than formatted into the SQL string, so input can never be executed as a command.

### Timestamps in UTC

Servers sit in different timezones and UK clocks change twice a year — on the night they go back, 1:30am happens twice. Storing UTC keeps every record directly comparable and unambiguous. Conversion to local time belongs at display, not storage.

### Uptime as an average

Up/down is stored as `1` or `0`, so uptime percentage for any site is `AVG(is_up) * 100` — a single line of SQL rather than application logic.

---

## Stack

| Layer | Technology |
|---|---|
| Language | Python 3 |
| Storage | SQLite |
| Configuration | JSON |
| Platform | Linux (Ubuntu Server) |
| Version control | Git |

---

## Running it

```bash
git clone https://github.com/abbashussein321/pulse.git
cd pulse
pip install requests
python3 check.py
```

Edit `sites.json` to change what's monitored:

```json
{
  "sites": [
    { "name": "Example", "url": "https://example.com" }
  ]
}
```

---

## Roadmap

Being added as the project develops:

- [ ] Continuous scheduling loop with configurable check interval
- [ ] Web dashboard showing current status, uptime percentage and recent history
- [ ] Containerisation with Docker and Docker Compose
- [ ] Deployment to Kubernetes (k3s) as Deployments and Services
- [ ] Infrastructure provisioning with Terraform
- [ ] Metrics collection with Prometheus and dashboards in Grafana
- [ ] CI/CD pipeline with GitHub Actions

---

## Known limitations

Stated deliberately — knowing where something is weak matters as much as building it.

- **No retries.** A single failed check marks a site down, when a brief network blip may be the real cause. Production monitoring would require consecutive failures before alerting.
- **Checks run sequentially.** Fine for a handful of endpoints; a hundred would be slow. Concurrency would be needed to scale.
- **SQLite suits this scale only.** Many sites with frequent checks would need PostgreSQL.
- **HTTP status only.** It confirms an endpoint responds, not that the application behind it is functioning correctly.
- **No authentication on the dashboard** once added.

---

## Author

Built by Abbas Hussein. Working towards cloud engineering.

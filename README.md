# Pulse

A lightweight uptime and availability monitor. Checks a configurable list of endpoints on a schedule, records every result with a timestamp, and alerts on state changes rather than on every failure.

Built to understand monitoring by building it rather than only configuring it.

It runs three ways: directly on Linux, as a Docker Compose stack alongside Prometheus and Grafana, or deployed onto Kubernetes.

---

## Why

Monitoring tools are easy to use and hard to reason about. Scheduling, storage, state tracking, alerting, deployment, each is a layer it's possible to depend on for years without ever seeing inside. This is a small version of all of them, built end to end, so none of it stays a black box.

It's deliberately small. The interesting part isn't the feature list, it's the design decisions.

---

## What it does

- Checks each configured endpoint and records the HTTP status code and response time
- Distinguishes between two different kinds of failure: an endpoint that responds badly (4xx/5xx) and one that doesn't respond at all (DNS failure, connection refused, timeout)
- Persists every check to SQLite with a UTC timestamp, so uptime can be calculated over time rather than just observed in the moment
- Alerts only on **state transitions**, up to down, down to up, not on every failed check
- Keeps the list of monitored endpoints in configuration, separate from the code
- Serves a dashboard showing current status and 24-hour uptime
- Exposes a Prometheus metrics endpoint, scraped and graphed in Grafana

There are two processes. `check.py` runs the checking loop and writes to the database. `app.py` serves the dashboard and reads from it. They share nothing except the database file, which is why they can be scaled and deployed separately.

---

## Design decisions

### Alert on state change, not on state

A monitor that alerts every five minutes during an outage gets muted within the hour, and then it catches nothing. Pulse notifies when a site changes state and stays quiet while the state is unchanged. One message when it breaks, one when it recovers.

This is the single most important design choice in the project.

### The monitor has to be more reliable than what it monitors

The first version crashed whenever an endpoint was genuinely unreachable, the exact situation monitoring exists for. Every check is now wrapped so that a failure is *recorded as a result* rather than ending the process. A monitor that dies silently is worse than no monitor, because you trust it.

### Configuration separated from code

Monitored endpoints live in `sites.json`. Adding or removing a site needs no code change, no review and no redeployment.

### Parameterised SQL throughout

All values are passed to SQLite as query parameters rather than formatted into the SQL string, so input can never be executed as a command.

### Timestamps in UTC

Servers sit in different timezones and UK clocks change twice a year, on the night they go back, 1:30am happens twice. Storing UTC keeps every record directly comparable and unambiguous. Conversion to local time belongs at display, not storage.

### Uptime as an average

Up/down is stored as `1` or `0`, so uptime percentage for any site is `AVG(is_up) * 100`, a single line of SQL rather than application logic.

### Metrics get pulled, not pushed

The app exposes `/metrics` and does nothing else with it. Prometheus decides when to come and scrape. That means the app never needs to know where its metrics end up, and the monitoring backend can be swapped without touching application code.

### Nothing secret in the repository

The alert webhook comes from an environment variable. The same image runs everywhere and gets different configuration injected at runtime, so there's no credential anywhere in version control and no separate build per environment.

### The database has to outlive the container

Anything written inside a container goes when the container does. Under Compose the database sits on a named volume, under Kubernetes on a PersistentVolumeClaim. A pod can be deleted and replaced without losing any history, which I tested by deleting one.

---

## Stack

| Layer | Technology |
|---|---|
| Language | Python 3 |
| Web | Flask, Jinja2 |
| Storage | SQLite |
| Configuration | JSON, environment variables |
| Metrics | Prometheus (`prometheus_client`) |
| Dashboards | Grafana |
| Containers | Docker, Docker Compose |
| CI | GitHub Actions |
| Infrastructure as code | Terraform |
| Orchestration | Kubernetes (k3s) |
| Platform | Ubuntu Server |

---

## Running it

### Directly

```bash
git clone https://github.com/abbashussein321/pulse.git
cd pulse
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python3 check.py     # the checking loop
python3 app.py       # the dashboard, on port 5000
```

### With Docker Compose

Brings up the app, Prometheus and Grafana together.

```bash
docker compose up -d
docker compose ps
```

Dashboard on port 5000, metrics on 5000/metrics, Prometheus on 9090, Grafana on 3000.

### On Kubernetes

The image is built locally rather than pulled, and k3s uses containerd rather than Docker, so it has to be imported across first. This catches people out, including me.

```bash
docker build -t pulse:latest .
docker save pulse:latest -o /tmp/pulse.tar
sudo k3s ctr images import /tmp/pulse.tar

kubectl apply -f k8s/pulse.yaml
kubectl get pods
```

Dashboard on port 30050 via NodePort. Rebuilding the image means repeating the save and import, otherwise k3s keeps running the old one.

### Terraform

```bash
cd infra
terraform init
terraform plan
terraform apply
```

### Configuration

`sites.json` controls what gets monitored:

```json
{
  "sites": [
    { "name": "Example", "url": "https://example.com" }
  ]
}
```

`PULSE_DB` sets the database path. `PYTHONUNBUFFERED=1` is set in the containers so logs actually appear, which is explained below.

---

## Things that caught me out

Worth writing down, because none of them produced a useful error message.

**An if/else indented four spaces instead of eight.** It sat outside the loop instead of inside it, so the whole thing ran once, against the last site only. Python was completely happy with it. No error, no warning, just quietly wrong results.

**A config file named `.yaml` while the mount in the compose file said `.yml`.** Docker silently creates a directory when a bind mount path doesn't exist, so Prometheus crash-looped on what it thought was its config, which meant Grafana couldn't resolve it, which surfaced as a DNS error four layers away from the actual typo.

**A container that was running, ready, zero restarts, and logging absolutely nothing.** Python buffers stdout when it isn't attached to a terminal, so the output was sitting in memory. Every health signal said fine. `PYTHONUNBUFFERED=1` fixed it. Healthy but silent turns out to be its own kind of broken.

---

## Built so far

Endpoint checking with status codes and response times, SQLite persistence, state-change alerting, a continuous scheduling loop, the Flask dashboard, Prometheus metrics with Grafana dashboards, Docker and Compose, a GitHub Actions pipeline that lints and builds on every push, Terraform for the container infrastructure, and the Kubernetes deployment with Deployments, a Service and a PersistentVolumeClaim.

Next up: a consecutive-failure threshold before alerting, concurrent checks, authentication on the dashboard, and resource requests and limits on the Kubernetes pods.

---

## Known limitations

Deliberate rather than overlooked.

- **No retries.** A single failed check marks a site down, when a brief network blip may be the real cause. Production monitoring would want consecutive failures before alerting.
- **Checks run sequentially.** Fine for a handful of endpoints, slow for a hundred. Concurrency would be needed to scale.
- **SQLite suits this scale only.** Many sites checked frequently would want PostgreSQL, and two services sharing one SQLite file would not survive being split across machines.
- **HTTP status only.** It confirms an endpoint responds, not that the application behind it is working correctly.
- **The dashboard has no authentication.** Fine on a private network, not on a public one.
- **The Kubernetes setup is single-node.** The PersistentVolumeClaim is `ReadWriteOnce`, which means one node at a time, so both Deployments have to land on the same node. A real cluster would need `ReadWriteMany` storage or the database moved out of the pod entirely.
- **No resource requests or limits set**, so the pods run as BestEffort and would be first to be evicted if the node ran short of memory.

---

## Author

Built by Abbas Hussein. Working towards cloud engineering.

# Pulse

A small uptime monitor. It checks a list of websites on a loop, saves every result with a timestamp, and messages me when something changes state.

This is a learning project. I work in a NOC and wanted to understand the tools I rely on by building small versions of them.

It runs three ways: straight on Linux, as a Docker Compose stack with Prometheus and Grafana, or on Kubernetes.

---

## Why

Monitoring tools are easy to use and hard to understand. Scheduling, storage, state tracking, alerting, deployment. Each one is a layer you can use for years without ever seeing inside it. This is a small version of all of them, built end to end, so none of it stays a black box for me.

It's small on purpose. The interesting part isn't the feature list, it's the decisions.

---

## What it does

- Checks each site and records the status code and how long it took
- Tells the difference between a site that answers badly (4xx/5xx) and one that doesn't answer at all (DNS failure, connection refused, timeout)
- Saves every check to SQLite with a UTC timestamp, so uptime can be worked out over time instead of just seen in the moment
- Only alerts when a site **changes state**, up to down or down to up, not on every failed check
- Keeps the list of sites in a config file, separate from the code
- Serves a dashboard with current status and 24 hour uptime
- Has a `/metrics` page that Prometheus scrapes, and Grafana graphs

There are two processes. `check.py` does the checking and writes to the database. `app.py` serves the dashboard and reads from it. They don't talk to each other, they just share the database file.

---

## Decisions I made

### Alert on state change, not on state

A monitor that messages you every five minutes during an outage gets muted within the hour, and then it catches nothing. Pulse only sends something when a site changes state. One message when it breaks, one when it comes back.

This is the most important decision in the whole project.

### The monitor has to be more reliable than the thing it's monitoring

My first version crashed whenever a site was properly unreachable, which is the exact thing monitoring is for. Now every check is wrapped so a failure gets *recorded as a result* instead of stopping the whole thing. A monitor that dies quietly is worse than no monitor, because you still trust it.

### Config kept out of the code

The sites live in `sites.json`. Adding or removing one doesn't mean touching the code or redeploying anything.

### Values passed to SQL as parameters

Nothing gets formatted into the SQL string. Everything is passed as a parameter, so input can't be run as a command.

### Everything stored in UTC

Servers sit in different timezones and UK clocks change twice a year. On the night they go back, 1:30am happens twice. Storing UTC means every record can be compared properly. Converting to local time is a display thing, not a storage thing.

### Uptime as an average

Up or down is stored as `1` or `0`, so uptime for any site is just `AVG(is_up) * 100`. One line of SQL instead of working it out in Python.

### Prometheus pulls, the app doesn't push

The app puts its numbers on `/metrics` and that's it. Prometheus decides when to come and read them. So the app never needs to know where its metrics are going, and I could swap Prometheus out without changing any code.

### No secrets in the repo

The alert webhook comes from an environment variable. Same image runs everywhere and gets its config at runtime, so there's nothing in Git that shouldn't be there.

### The database has to survive the container

Anything written inside a container disappears when the container does. So the database sits on a named volume under Compose, and a PersistentVolumeClaim under Kubernetes. I tested it by deleting a pod. The data was still there.

---

## Stack

| Layer | What I used |
|---|---|
| Language | Python 3 |
| Web | Flask, Jinja2 |
| Database | SQLite |
| Config | JSON, environment variables |
| Metrics | Prometheus |
| Graphs | Grafana |
| Containers | Docker, Docker Compose |
| CI | GitHub Actions |
| Infrastructure as code | Terraform |
| Orchestration | Kubernetes (k3s) |
| OS | Ubuntu Server |

---

## Running it

### Straight on Linux

```bash
git clone https://github.com/abbashussein321/pulse.git
cd pulse
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python3 check.py     # the checking loop
python3 app.py       # the dashboard, port 5000
```

### Docker Compose

Starts the app, Prometheus and Grafana together.

```bash
docker compose up -d
docker compose ps
```

Dashboard on 5000, metrics on 5000/metrics, Prometheus on 9090, Grafana on 3000.

### Kubernetes

The image is built locally, and k3s uses containerd instead of Docker, so it has to be imported across first. This caught me out.

```bash
docker build -t pulse:latest .
docker save pulse:latest -o /tmp/pulse.tar
sudo k3s ctr images import /tmp/pulse.tar

kubectl apply -f k8s/pulse.yaml
kubectl get pods
```

Dashboard on port 30050. If you rebuild the image you have to do the save and import again, or k3s just keeps running the old one.

### Terraform

```bash
cd infra
terraform init
terraform plan
terraform apply
```

### Config

`sites.json` is what gets monitored:

```json
{
  "sites": [
    { "name": "Example", "url": "https://example.com" }
  ]
}
```

`PULSE_DB` sets where the database lives. `PYTHONUNBUFFERED=1` is set in the containers so the logs actually show up, which is explained below.

---

## Things that caught me out

Writing these down because none of them gave me a useful error.

**An if/else indented four spaces instead of eight.** It ended up outside the loop instead of inside it, so the whole thing ran once, on the last site only. Python didn't complain at all. No error, no warning, just wrong results.

**A config file called `.yaml` when the compose file said `.yml`.** Docker quietly makes a directory when a bind mount path doesn't exist, so Prometheus kept crashing on what it thought was its config. Grafana then couldn't find Prometheus, so what I actually saw was a DNS error, nowhere near the real problem.

**A container that was running, ready, no restarts, and logging nothing at all.** Python holds onto its output when it isn't writing to a terminal, so everything was sat in memory. Every health check said it was fine. `PYTHONUNBUFFERED=1` sorted it. Turns out healthy and silent is its own kind of broken.

---

## What's in it so far

Site checking with status codes and response times, SQLite storage, alerts on state change, a loop with a set interval, the Flask dashboard, Prometheus metrics and Grafana graphs, Docker and Compose, a GitHub Actions pipeline that lints and builds on every push, Terraform for the container setup, and the Kubernetes deployment with two Deployments, a Service and a PersistentVolumeClaim.

Still to do: wait for a few failures in a row before alerting, run the checks at the same time instead of one after another, put a login on the dashboard, and set resource limits on the pods.

---

## What's wrong with it

I know about these.

- **No retries.** One failed check marks a site down, when it might just be a blip. Proper monitoring would wait for a few in a row.
- **Checks run one after another.** Fine for a handful of sites, slow for a hundred.
- **SQLite only suits this size.** Lots of sites checked often would need Postgres, and two services sharing one SQLite file wouldn't work across separate machines.
- **It only checks the HTTP status.** It tells you the site answered, not that the app behind it is actually working.
- **No login on the dashboard.** Fine on my own network, not fine anywhere public.
- **The Kubernetes setup is one node.** The volume is `ReadWriteOnce`, which means one node at a time, so both Deployments have to end up on the same node. A real cluster would need `ReadWriteMany`, or the database moved out of the pod.
- **No resource limits on the pods**, so they're BestEffort and would be the first things killed if the node ran low on memory.

---

## Author

Built by Abbas Hussein. Working towards cloud engineering.

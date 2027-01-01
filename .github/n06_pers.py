#!/usr/bin/env python3
"""N-06: create an approvability run in the personal workspace (github_user/163112241)
from a workflow in manusiax/repo-pub, then probe run-object access with its jobToken.
Prints no token material."""
import json, os, time, urllib.request, urllib.error, base64

BASE = "https://actions.macroscope.com"
REPO = "manusiax/repo-pub"
HEAD = os.environ["HEAD"]
PRBASE = os.environ["PRBASE"]
ORG_RUN = os.environ["ORG_RUN"]
ORG_APPROV_RUN = os.environ["ORG_APPROV_RUN"]
V1 = {"X-Macroscope-Action-Version": "v1"}


def log(*a):
    print("N06|" + "|".join(str(x) for x in a), flush=True)


def call(method, url, body=None, token=None, headers=None):
    h = {"Accept": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    if headers:
        h.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)


def mint(aud):
    url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    sep = "&" if "?" in url else "?"
    st, tx = call("GET", url + sep + "audience=" + aud, token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])
    if st != 200:
        return None
    return json.loads(tx)["value"]


def claims(t):
    p = t.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


oidc = mint("macroscope")
c = claims(oidc)
log("oidc.claims", json.dumps({k: c.get(k) for k in ("aud", "iss", "repository", "repository_id", "event_name", "ref", "sha")}))

body = {"repository": REPO, "review": {"kind": "approvability"},
        "idempotencyDiscriminator": "n06-pers-" + str(int(time.time())),
        "commit": HEAD, "base": PRBASE, "pullRequest": 2}
st, tx = call("POST", BASE + "/api/v1/github-actions/agent-runs", body, oidc, V1)
log("start", st, tx[:500])
try:
    j = json.loads(tx)
except Exception:
    j = {}
rid = j.get("runId", "")
jt = j.get("jobToken", "")
if not rid:
    raise SystemExit(0)
log("runId", rid, "jobToken.len", len(jt))
# token claims (no token printed)
try:
    log("jobToken.claims", json.dumps({k: v for k, v in claims(jt).items() if k in ("iss", "sub", "aud", "exp", "iat", "workspacePk", "runId")}))
except Exception as e:
    log("jobToken.claims.err", e)

for i in range(6):
    time.sleep(3)
    st, tx = call("GET", BASE + "/api/v1/github-actions/agent-runs/" + rid, None, jt, V1)
    log(f"poll{i}", st, tx[:400])
    try:
        if json.loads(tx).get("status") in ("failed", "completed", "cancelled", "succeeded"):
            break
    except Exception:
        pass

# access checks on the finished/failed personal run and on org runs, with the personal jobToken
for label, url, tok in [
    ("own.run.noauth", BASE + "/api/v1/github-actions/agent-runs/" + rid, None),
    ("own.run.junk", BASE + "/api/v1/github-actions/agent-runs/" + rid, "junk"),
    ("own.run.jobtoken", BASE + "/api/v1/github-actions/agent-runs/" + rid, jt),
    ("org.run.jobtoken", BASE + "/api/v1/github-actions/agent-runs/" + ORG_RUN, jt),
    ("org.approv.run.jobtoken", BASE + "/api/v1/github-actions/agent-runs/" + ORG_APPROV_RUN, jt),
    ("own.run.jobtoken.session", BASE + "/api/v1/github-actions/agent-runs/" + rid + "/session", jt),
    ("own.run.jobtoken.logs", BASE + "/api/v1/github-actions/agent-runs/" + rid + "/logs", jt),
    ("own.run.jobtoken.diff", BASE + "/api/v1/github-actions/agent-runs/" + rid + "/diff", jt),
    ("own.run.jobtoken.config", BASE + "/api/v1/github-actions/agent-runs/" + rid + "/config", jt),
    ("own.run.jobtoken.tokens", BASE + "/api/v1/github-actions/agent-runs/" + rid + "/tokens", jt),
]:
    st, tx = call("GET", url, None, tok, V1)
    log(label, st, tx[:300])
log("runId.for.parent", rid)
log("done")

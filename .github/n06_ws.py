#!/usr/bin/env python3
"""N-06: cross-workspace idempotency probe — personal-workspace OIDC + org run's discriminator."""
import json, os, time, urllib.request, urllib.error, base64

BASE = "https://actions.macroscope.com"
REPO = "manusiax/repo-pub"
HEAD = os.environ["HEAD"]
PRBASE = os.environ["PRBASE"]
ORG_RUN = os.environ["ORG_RUN"]
V1 = {"X-Macroscope-Action-Version": "v1"}


def log(*a):
    print("N06W|" + "|".join(str(x) for x in a), flush=True)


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
    return json.loads(tx)["value"] if st == 200 else None


def claims(t):
    p = t.split(".")[1]
    p += "=" * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


oidc = mint("macroscope")
log("oidc", json.dumps({k: claims(oidc).get(k) for k in ("repository", "sha", "aud")}))

for disc in ["n06-idem-1798811584", "n06-idem-1798811585", "n06-idem-1798811586"]:
    body = {"repository": REPO, "review": {"kind": "approvability"},
            "idempotencyDiscriminator": disc, "commit": HEAD, "base": PRBASE, "pullRequest": 2}
    st, tx = call("POST", BASE + "/api/v1/github-actions/agent-runs", body, oidc, V1)
    log("cross.disc." + disc, st, tx[:300].replace("\n", " "))
    try:
        j = json.loads(tx)
    except Exception:
        continue
    rid = j.get("runId", "")
    jt = j.get("jobToken", "")
    log("cross." + disc, "runId", rid, "equals_org_run", str(rid == ORG_RUN), "jtlen", len(jt))
    if jt:
        c = claims(jt)
        log("cross.claims." + disc, json.dumps({k: c.get(k) for k in ("sub", "workspacePk", "exp")}))
        if rid:
            st2, t2 = call("GET", BASE + "/api/v1/github-actions/agent-runs/" + rid, None, jt, V1)
            log("cross.poll." + disc, st2, t2[:300].replace("\n", " "))
log("done")

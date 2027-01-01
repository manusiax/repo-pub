#!/usr/bin/env python3
"""O-01b: scoped Approvability gate on the personal workspace (manusiax/repo-pub)."""
import json, os, time, urllib.request, urllib.error

BASE = "https://actions.macroscope.com"
REPO = "manusiax/repo-pub"
HEAD = "e28efbf1a962d83a1a4fd7092efdf42c33a9b3fc"
PRBASE = "5e97c94daf8a6f1e402637b8e47bb2ca64526337"
V1 = {"X-Macroscope-Action-Version": "v1"}


def log(*a):
    print("O01B|" + "|".join(str(x) for x in a), flush=True)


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
    st, tx = call("GET", url + sep + "audience=" + aud,
                  token=os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])
    return json.loads(tx)["value"] if st == 200 else None


def run_variant(name, body, token, polls=6, sleep=2.5):
    st, tx = call("POST", BASE + "/api/v1/github-actions/agent-runs", body, token, V1)
    log(name + ".start", st, tx[:500].replace("\n", " "))
    if st == 202:
        j = json.loads(tx)
        rid, jt = j.get("runId"), j.get("jobToken")
        for i in range(polls):
            time.sleep(sleep)
            st2, tx2 = call("GET", BASE + "/api/v1/github-actions/agent-runs/" + rid, None, jt, V1)
            log(name + ".poll" + str(i + 1), st2, tx2[:300].replace("\n", " "))
            if any(s in tx2 for s in ('"status":"succeeded"', '"status":"failed"', '"status":"cancelled"')):
                break


def main():
    oidc = mint("macroscope")
    log("oidc", bool(oidc), "repo", REPO, "head", HEAD, "base", PRBASE)
    SCOPE = {"name": "inventory", "checkName": "Inventory review", "files": ["R208-ORG-FORK.md"],
             "analysis": "parent", "responsible": {"users": ["torvalds", "manusiax"],
                                                   "teams": ["acme/inventory"]}}
    b = {"repository": REPO, "review": {"kind": "approvability"},
         "idempotencyDiscriminator": "o01b-control-%d" % int(time.time()),
         "commit": HEAD, "base": PRBASE, "pullRequest": 2}
    run_variant("control_unscoped", b, oidc)
    b = json.loads(json.dumps(b))
    b["idempotencyDiscriminator"] = "o01b-full-%d" % int(time.time())
    b["scopes"] = [SCOPE]
    run_variant("full_foreign", b, oidc)
    b2 = json.loads(json.dumps(b))
    b2["idempotencyDiscriminator"] = "o01b-min-%d" % int(time.time())
    b2["scopes"] = [{"name": "a", "checkName": "A review", "files": ["R208-ORG-FORK.md"]}]
    run_variant("minimal", b2, oidc)
    b3 = {"repository": REPO, "review": {"kind": "approvability", "scopes": [SCOPE]},
          "idempotencyDiscriminator": "o01b-nested-%d" % int(time.time()),
          "commit": HEAD, "base": PRBASE, "pullRequest": 2}
    run_variant("nested_in_review", b3, oidc)
    log("done")


if __name__ == "__main__":
    main()

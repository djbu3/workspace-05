"""One anonymous GET after seeing a public code-owner team request in the UI."""
from api import Client, ROOT, utc, write_json

def run():
    client=Client(budget=1)
    data,headers=client.get("/repos/devcontainers/cli/issues/1258/timeline?per_page=100","team_fixture")
    req=[e for e in data if e.get("event")=="review_requested"]
    counted={"team_with_id":0,"user_with_id":0,"other_or_unknown":0,
             "requester_present":0,"dated":0}
    for event in req:
        typed=event.get("requested_reviewer") or {}
        team=event.get("requested_team") or (typed if typed.get("slug") and not typed.get("login") else {})
        if team.get("id") is not None:counted["team_with_id"]+=1
        elif typed.get("type")=="User" and typed.get("id") is not None:counted["user_with_id"]+=1
        else:counted["other_or_unknown"]+=1
        counted["requester_present"]+=bool((event.get("review_requester") or {}).get("id"))
        counted["dated"]+=bool(event.get("created_at"))
    receipt=dict(as_of=utc(),calls=client.calls,response_bytes=client.bytes,timeline_rows=len(data),
                 complete='rel="next"' not in headers.get("Link",""),request_events=len(req),**counted)
    write_json(ROOT/"tables/team-control.json",receipt)
    print(receipt)
if __name__=="__main__":run()

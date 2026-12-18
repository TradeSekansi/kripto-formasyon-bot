"""Convert the linked historical public CSV for research. No download or dataset redistribution."""
import csv,sys
from datetime import datetime,timezone
if len(sys.argv)!=3:
    raise SystemExit("python examples/repro_history.py downloaded.csv converted.csv")
with open(sys.argv[1],encoding="utf-8-sig",newline="") as f:
    rows=list(csv.DictReader(f))
rows.sort(key=lambda x:x["date"])
with open(sys.argv[2],"w",encoding="utf8",newline="") as f:
    writer=csv.writer(f);writer.writerow(["open_time_ms","open","high","low","close","volume"])
    for r in rows:
        t=int(datetime.strptime(r["date"],"%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()*1000)
        writer.writerow([t,*[r[k] for k in ("open","high","low","close","volume")]])

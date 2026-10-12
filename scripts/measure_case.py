"""Run one explicitly requested case-study stage in a fresh measured process.

Never launches another stage, acquires data, or retries a final evaluation.
RSS is sampled every 20 ms; it is an approximate observed peak, not a guarantee.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import psutil

from neurosignal_lab.config import Settings
from neurosignal_lab.storage import Catalog


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices=["prepare","development","final","reproduce"])
    parser.add_argument("--audit",type=Path)
    args=parser.parse_args()
    command=[sys.executable,"-m","neurosignal_lab","case-study",args.stage]
    if args.audit is not None:
        command.extend(["--audit",str(args.audit)])
    catalog=Catalog(Settings.from_env().workspace)
    identifier=uuid4().hex
    target=catalog.path("artifacts","case-resources",identifier+".json")
    target.parent.mkdir(parents=True,exist_ok=True)
    stdout=target.with_suffix(".stdout.txt");stderr=target.with_suffix(".stderr.txt")
    started=datetime.now(timezone.utc).isoformat();clock=time.perf_counter();peak=0
    with stdout.open("x",encoding="utf-8") as out,stderr.open("x",encoding="utf-8") as err:
        process=subprocess.Popen(command,stdout=out,stderr=err)
        probe=psutil.Process(process.pid)
        while process.poll() is None:
            try:
                processes=[probe,*probe.children(recursive=True)]
                peak=max(peak,sum(p.memory_info().rss for p in processes if p.is_running()))
            except (psutil.NoSuchProcess,psutil.AccessDenied):
                pass
            time.sleep(.02)
    result={"stage":args.stage,"started_at":started,"returncode":process.returncode,
            "elapsed_seconds":time.perf_counter()-clock,"sampled_peak_rss_bytes":peak,
            "sampling_interval_seconds":.02,"scope":"fresh CLI process and children; sampled RSS",
            "stdout":stdout.name,"stderr":stderr.name}
    target.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"report":str(target),**result},indent=2))
    raise SystemExit(process.returncode)


if __name__=="__main__":
    main()

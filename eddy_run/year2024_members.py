"""Annual North Atlantic GLOENS member retention; resumable per member/cycle."""
import argparse
from datetime import date, timedelta
from pathlib import Path
import os
import numpy as np
import pandas as pd
from eddy_run.ond2024 import gloens_store
from eddy_detect.gloens_members import detect_members
from eddy_track.gloens_members import track_members
from eddy_track.match_obs_gloens import POLARITIES, read_tracks, initial_matches

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-root", type=Path, default=Path("data_2024_members"))
    p.add_argument("--obs-root", type=Path, required=True)
    p.add_argument("--first-week", type=int, default=1)
    p.add_argument("--last-week", type=int, default=52)
    p.add_argument("--first-member", type=int, default=1)
    p.add_argument("--last-member", type=int, default=50)
    p.add_argument("--execute", action="store_true")
    a = p.parse_args()
    if not (1 <= a.first_week <= a.last_week <= 52 and 1 <= a.first_member <= a.last_member <= 50):
        p.error("Invalid week/member range")
    obsdir = a.obs_root / "GLOENS/OBS/TRACK"
    for week in range(a.first_week, a.last_week+1):
        wed = date(2024,1,3)+timedelta(days=7*(week-1))
        thu = wed+timedelta(days=1)
        cycle = wed.strftime("%Y%m%d")
        root = a.output_root / "CYCLES" / cycle
        store = gloens_store(thu)
        print(f"{cycle}: {store}; members {a.first_member}-{a.last_member}", flush=True)
        if not a.execute:
            continue
        obs = {pol: read_tracks(obsdir / f"{pol}.nc", thu.isoformat(), 28) for pol in POLARITIES}
        for member in range(a.first_member, a.last_member+1):
            folder = root / "GLOENS/MEMBERS" / f"member_{member:03d}"
            target = folder / "retention.csv"
            if target.is_file():
                old = pd.read_csv(target)
                if len(old) == 56 and set(old.forecast_day) == set(range(1,29)) and not old.duplicated(["polarity","forecast_day"]).any():
                    print(f"Skip completed {cycle} member {member}", flush=True)
                    continue
            detect_members(store, root, first_member=member, last_member=member, last_day=28)
            track_members(root, first_member=member, last_member=member, expected_days=28)
            rows = []
            for pol in POLARITIES:
                pred = read_tracks(folder / "TRACK" / f"{pol}.nc", thu.isoformat(), 28)
                matches = initial_matches(obs[pol], pred, 50)
                for day in range(28):
                    n = sum(day in obs[pol][oi] and day in pred[mi] for oi, mi, _ in matches)
                    rows.append(dict(cycle=cycle, member=member, polarity=pol,
                                     forecast_day=day+1, initial_pairs=len(matches), retained_pairs=n))
            tmp = target.with_suffix(".tmp")
            pd.DataFrame(rows).to_csv(tmp,index=False)
            os.replace(tmp,target)
            print(f"Saved {target}", flush=True)

if __name__ == "__main__":
    main()

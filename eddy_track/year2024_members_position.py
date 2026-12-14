"""Annual member-to-AVISO separation distance from existing tracks."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from eddy_track.year2024_sixway import cycle_dates
from eddy_track.match_obs_gloens import POLARITIES, read_tracks, initial_matches
from eddy_track.gloens_displacement import haversine_km

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--members-root", type=Path, default=Path("data_2024_members"))
    p.add_argument("--obs-root", type=Path, default=Path("data_2024/OBS_FULL"))
    p.add_argument("--output-root", type=Path, default=Path("data_2024_fourway"))
    a = p.parse_args()
    out = a.output_root / "COMPARISON_FULL/FIGURES"
    out.mkdir(parents=True, exist_ok=True)
    obsdir = a.obs_root / "GLOENS/OBS/TRACK"
    rows = []
    for cycle, _, thu in cycle_dates():
        obs = {pol: read_tracks(obsdir / f"{pol}.nc", thu.isoformat(), 28) for pol in POLARITIES}
        for member in range(1,51):
            folder = a.members_root / "CYCLES" / cycle / "GLOENS/MEMBERS" / f"member_{member:03d}"
            for pol in POLARITIES:
                pred = read_tracks(folder / "TRACK" / f"{pol}.nc", thu.isoformat(), 28)
                matches = initial_matches(obs[pol], pred, 50)
                for oi, mi, _ in matches:
                    for day in obs[pol][oi].keys() & pred[mi].keys():
                        d = float(haversine_km(*obs[pol][oi][day], *pred[mi][day]))
                        rows.append((cycle,member,pol,day+1,d))
        print(f"Completed {cycle}", flush=True)
    data = pd.DataFrame(rows, columns=["cycle","member","polarity","forecast_day","position_error_km"])
    agg = data.groupby(["member","forecast_day"],as_index=False).position_error_km.agg(
        count="count",median="median",mean="mean",q25=lambda x:x.quantile(.25),q75=lambda x:x.quantile(.75))
    agg.to_csv(out / "year2024_members_position_by_day.csv",index=False)
    envelope = agg.groupby("forecast_day",as_index=False)["median"].agg(
        median="median",q05=lambda x:x.quantile(.05),q95=lambda x:x.quantile(.95),members="count")
    envelope.to_csv(out / "year2024_members_position_envelope.csv",index=False)
    base = pd.read_csv(out / "year2024_sixway_position_by_day.csv")
    palette = {"GLONET":"#2CA02C","GLONET3":"#D62728","GLOENS_MEAN":"#1F77B4","GLO12_NATIVE45_LP15":"#FF7F0E"}
    labels = {"GLONET":"GLONET","GLONET3":"GLONET3","GLOENS_MEAN":"GLOENS mean","GLO12_NATIVE45_LP15":"GLO12 native45 LP15"}
    for horizon in (9,28):
        fig,ax=plt.subplots(figsize=(12,7))
        for member, sub in agg.groupby("member"):
            sub=sub[sub.forecast_day<=horizon].sort_values("forecast_day")
            ax.plot(sub.forecast_day,sub["median"],color="gray",alpha=.32,lw=.8,label="Individual GLOENS members" if member==1 else None)
        sub=envelope[envelope.forecast_day<=horizon]
        ax.fill_between(sub.forecast_day.to_numpy(),sub.q05.to_numpy(),sub.q95.to_numpy(),color="gray",alpha=.16,label="Member 5–95% range")
        ax.plot(sub.forecast_day,sub["median"],color="black",ls="--",lw=2,label="Median of member medians")
        for model,color in palette.items():
            sub=base[(base.configuration==model)&(base.forecast_day<=horizon)].sort_values("forecast_day")
            if sub.empty:
                raise ValueError(f"Missing comparison data for {model}")
            ax.plot(sub.forecast_day,sub["median"],color=color,lw=2.5,marker="o",ms=3,label=labels[model])
        ax.set(xlim=(1,horizon),ylim=(0,None),xlabel="Forecast day (day 1 = initialization)",ylabel="Median eddy-center separation (km)",title="2024 — Forecast eddy separation from AVISO")
        ax.set_xticks(range(1,10) if horizon==9 else [1,4,7,10,13,16,19,22,25,28])
        ax.tick_params(axis="both",labelsize=15)
        ax.xaxis.label.set_size(16)
        ax.yaxis.label.set_size(16)
        ax.title.set_fontsize(17)
        ax.legend(fontsize=13,ncol=2)
        ax.grid(alpha=.2)
        fig.tight_layout()
        fig.savefig(out / f"year2024_members_position_{horizon}d.png",dpi=250)
        plt.close(fig)

if __name__=="__main__":
    main()

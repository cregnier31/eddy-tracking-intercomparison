"""Plot annual retention for all 50 GLOENS members and four reference models."""
import argparse
from pathlib import Path
from datetime import date, timedelta
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

MODELS = {
    "GLOENS_MEAN": ("GLOENS mean", "#1F77B4", 28),
    "GLONET": ("GLONET", "#2CA02C", 10),
    "GLONET3": ("GLONET3", "#D62728", 9),
    "GLO12_NATIVE45_LP15": ("GLO12 native 1/12° (45 px, Gaussian 15 km)", "#FF7F0E", 10),
}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--members-root", type=Path, default=Path("data_2024_members"))
    p.add_argument("--output-root", type=Path, default=Path("data_2024_fourway"))
    a = p.parse_args()
    out = a.output_root / "COMPARISON_FULL/FIGURES"
    frames = []
    expected = {(pol, d) for pol in ("Cyclonic", "Anticyclonic") for d in range(1,29)}
    for w in range(52):
        cycle = (date(2024,1,3)+timedelta(days=7*w)).strftime("%Y%m%d")
        for m in range(1,51):
            path = a.members_root / "CYCLES" / cycle / "GLOENS/MEMBERS" / f"member_{m:03d}" / "retention.csv"
            f = pd.read_csv(path, dtype={"cycle":str})
            if len(f)!=56 or set(zip(f.polarity,f.forecast_day))!=expected or not (f.cycle==cycle).all() or not (f.member==m).all():
                raise ValueError(f"Invalid member/cycle rows: {path}")
            counts = f[["initial_pairs","retained_pairs"]].to_numpy(dtype=float)
            if not np.isfinite(counts).all() or (counts<0).any() or (counts!=np.floor(counts)).any() or (f.retained_pairs>f.initial_pairs).any() or (f.groupby("polarity").initial_pairs.nunique()!=1).any() or not (f.loc[f.forecast_day==1,"retained_pairs"]==f.loc[f.forecast_day==1,"initial_pairs"]).all():
                raise ValueError(f"Invalid retention counts: {path}")
            frames.append(f)
    data = pd.concat(frames, ignore_index=True)
    pooled = data.groupby(["member","forecast_day"],as_index=False).agg(cycles=("cycle","nunique"),initial_pairs=("initial_pairs","sum"),retained_pairs=("retained_pairs","sum"))
    pooled["retention_percent"] = 100*pooled.retained_pairs/pooled.initial_pairs.replace(0,np.nan)
    envelope = pooled.groupby("forecast_day").retention_percent.agg(median="median",q05=lambda x:x.quantile(.05),q95=lambda x:x.quantile(.95),members="count").reset_index()
    if not (envelope.members==50).all():
        raise ValueError("Undefined annual retention for at least one member")
    base = pd.read_csv(out/"year2024_sixway_tracking_retention_by_day.csv")
    for key, (_,_,horizon) in MODELS.items():
        sub = base[base.configuration==key]
        if len(sub)!=horizon or set(sub.forecast_day)!=set(range(1,horizon+1)) or not (sub.cycles==52).all():
            raise ValueError(f"Incomplete reference retention: {key}")
    pooled.to_csv(out/"year2024_members_retention_by_day.csv",index=False)
    envelope.to_csv(out/"year2024_members_retention_envelope.csv",index=False)
    for horizon in (9,28):
        fig, ax = plt.subplots(figsize=(12,7))
        for m, sub in pooled.groupby("member"):
            sub = sub[sub.forecast_day<=horizon].sort_values("forecast_day")
            ax.plot(sub.forecast_day,sub.retention_percent,color="0.65",alpha=.45,lw=.8,label="50 GLOENS members" if m==1 else None)
        e = envelope[envelope.forecast_day<=horizon]
        ax.fill_between(e.forecast_day.to_numpy(),e.q05.to_numpy(),e.q95.to_numpy(),color="0.5",alpha=.2,label="Member 5–95% range")
        ax.plot(e.forecast_day,e["median"],"k--",lw=2,label="Median of members")
        for key,(label,color,_) in MODELS.items():
            sub = base[(base.configuration==key)&(base.forecast_day<=horizon)].sort_values("forecast_day")
            ax.plot(sub.forecast_day,sub.retention_percent,color=color,lw=2.5,marker="o",ms=3.5,label=label)
        ax.set(xlim=(1,horizon),ylim=(0,105),xlabel="Forecast day (day 1 = initialization)",ylabel="Initially matched pairs still tracked (%)",title=f"Full year 2024 — Tracking retention ({horizon} days)")
        ax.set_xticks(range(1,10) if horizon==9 else [1,4,7,10,14,18,21,25,28])
        ax.tick_params(labelsize=15)
        ax.xaxis.label.set_size(16)
        ax.yaxis.label.set_size(16)
        ax.title.set_fontsize(17)
        ax.grid(alpha=.2)
        ax.legend(ncol=2,frameon=False,fontsize=13)
        fig.text(.5,.02,"52 weekly cycles; pooled by initial pair count; fixed initial track IDs, no rematching.",ha="center",fontsize=11)
        fig.subplots_adjust(bottom=.16)
        path=out/f"year2024_members_retention_{horizon}d.png"
        fig.savefig(path,dpi=250,bbox_inches="tight")
        plt.close(fig)
        print(f"Saved {path}",flush=True)

if __name__=="__main__":
    main()

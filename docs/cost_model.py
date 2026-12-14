"""Back-of-envelope cost model for recording and rendering montages on rented GPUs.

Run: python3 docs/cost_model.py. Change the numbers below and run it again. Nothing here is imported by the app.
Numbers marked "measured" come from comments in csdm.py and the README; the rest are estimates, see the analysis.
"""

# --- Work per CS2 launch and per recorded second (measured on the dev machine, csdm.py) ---
LAUNCH_S = 25          # measured: start and close CS2 in headless gamescope
POV_S_PER_S = 5.0      # measured: machine seconds per recorded second, first person
CAM_S_PER_S = 6.5      # measured: 5 plus 1.5 for guncam.steady
CAM_PLAN_S = 15        # measured: working out the camera moves (positions export)
STUDY_S_PER_CLIP = 15  # measured (README): moves.study on CPU torch
STUDY_GPU_S = 3        # estimate: the same models with CUDA torch
POSITIONS_S_PER_DEMO = 20  # app.py progress estimate for the positions export
PREVIEW_S_PER_CLIP = 6     # estimate: edit.make_preview
EXPORT_S_PER_FORMAT = 90   # estimate: edit.render, one format of a ~65 s video

# --- What a video needs ---
VIDEOS = {
    #            clips, POV seconds recorded, matches (CS2 launches), guncam launches, guncam seconds, exports, formats
    "light":   dict(clips=10, pov=70, matches=3, cam_launches=0, cam=0, exports=1.0, formats=1),
    "typical": dict(clips=12, pov=90, matches=4, cam_launches=1, cam=8, exports=1.5, formats=2),
    "heavy":   dict(clips=16, pov=120, matches=6, cam_launches=2, cam=16, exports=2.0, formats=2),
}


def machine_seconds(v, gpu_study=False):
    record = (v["matches"] * LAUNCH_S + POV_S_PER_S * v["pov"]
              + v["cam_launches"] * LAUNCH_S + CAM_S_PER_S * v["cam"] + CAM_PLAN_S * bool(v["cam"]))
    study = v["clips"] * (STUDY_GPU_S if gpu_study else STUDY_S_PER_CLIP) + v["matches"] * POSITIONS_S_PER_DEMO
    preview = v["clips"] * PREVIEW_S_PER_CLIP
    export = v["exports"] * v["formats"] * EXPORT_S_PER_FORMAT
    return {"record": record, "study": study, "preview": preview, "export": export,
            "total": record + study + preview + export}


# --- Machines: USD per hour, a hardware factor against the dev machine (estimate), billing overhead ---
# overhead: boot, idle tails and spot interruptions on hourly machines; a monthly server is costed by utilisation instead.
MACHINES = {
    "AWS g6.xlarge L4, spot":         dict(rate=0.35, factor=1.3, overhead=1.25),
    "AWS g6.xlarge L4, on-demand":    dict(rate=0.805, factor=1.3, overhead=1.25),
    "GCP g2-standard-4 L4, spot":     dict(rate=0.28, factor=1.3, overhead=1.25),
    "AWS g4dn.xlarge T4, on-demand":  dict(rate=0.526, factor=1.6, overhead=1.25),
    "Hetzner GEX44, 60% busy":        dict(rate=272.10 / 730 / 0.60, factor=1.0, overhead=1.0),
    "Hetzner GEX44, 85% busy":        dict(rate=272.10 / 730 / 0.85, factor=1.0, overhead=1.0),
}
STORAGE_EGRESS_PER_VIDEO = 0.02  # R2-style storage, no egress fees; about 0.04 on S3 with egress
INGEST_PER_VIDEO = 0.01          # demo download and analysis on small CPU machines


def per_video(machine, video, gpu_study=False):
    m = MACHINES[machine]
    hours = machine_seconds(VIDEOS[video], gpu_study)["total"] * m["factor"] * m["overhead"] / 3600
    return hours, hours * m["rate"] + STORAGE_EGRESS_PER_VIDEO + INGEST_PER_VIDEO


def monthly(price, videos, cost_per_video, annual=False):
    fee = 0.029 * price + (0.30 / 12 if annual else 0.30)  # card fees, charged monthly or once a year
    cogs = videos * cost_per_video
    margin = price - fee - cogs
    return cogs, fee, margin, margin / price


if __name__ == "__main__":
    print("Machine time per video on the dev machine, minutes (as the code is today):")
    for name, v in VIDEOS.items():
        s = machine_seconds(v)
        print(f"  {name:8} " + "  ".join(f"{k} {s[k] / 60:4.1f}" for k in s))
    print("  typical, study on CUDA:", f"{machine_seconds(VIDEOS['typical'], True)['total'] / 60:.1f}")

    print("\nBilled hours and cost per video, USD (typical / light / heavy):")
    for name in MACHINES:
        row = [per_video(name, v) for v in ("typical", "light", "heavy")]
        print(f"  {name:31} " + "  ".join(f"{h:.2f} h ${c:.2f}" for h, c in row))

    print("\nPer subscriber per month at $5.99 (card fees on monthly billing):")
    for label, n, cost in (("3 videos at $0.22", 3, 0.22), ("8 videos at $0.30", 8, 0.30), ("20 videos at $0.30", 20, 0.30)):
        cogs, fee, margin, share = monthly(5.99, n, cost)
        print(f"  {label:20} cost ${cogs:5.2f}  card fee ${fee:.2f}  left ${margin:5.2f}  ({share:.0%})")

    fixed = 272 + 60 + 40  # one dedicated GPU server, API/DB/ingest machines, storage and monitoring
    print(f"\nFixed ${fixed}/month is covered by {fixed / monthly(5.99, 3, 0.22)[2]:.0f} subscribers at 3 videos/month")
    per_server = 730 * 0.6 * 3600 / (machine_seconds(VIDEOS['typical'])['total'])
    print(f"One GEX44 at 60% busy makes ~{per_server:.0f} typical videos/month, ~{per_server / 3:.0f} subscribers at 3/month")

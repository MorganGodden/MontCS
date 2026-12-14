# Recording clips on rented cloud GPUs: costs, and whether this can be a SaaS

December 2026. The numbers can be rerun with `python3 docs/cost_model.py`; change its assumptions there.

## Verdict

**Compute cost is not what decides this.** A typical one-minute montage needs about 20 minutes of machine time on the dev PC with the code as it is, and probably closer to 30 on a cloud L4. On a spot L4 or a dedicated Hetzner GPU server that is about **$0.15–0.30 a video**, including storage. Players can only make 2–8 videos a month, because they run out of multi-kills. That puts the cost at roughly **$0.50–2.50 per subscriber a month**, against a market price of about $5–12. Gross margin would be about 80% for a typical user and about 50% for a heavy one, as long as "unlimited" plans are capped.

What could stop it is outside the compute bill:

1. **Steam accounts.** Every CS2 that records in the cloud has to be signed in to a Steam account you run. Turning share codes into demo links also needs one. That is automated, commercial use of Steam, which the Steam Subscriber Agreement restricts.
2. **Music.** `yt-dlp` downloads from YouTube. A paid service that renders copyrighted songs into videos it hosts takes on copyright liability. This has to go before launch.
3. **CS2 updates.** They break old demos and CS Demo Manager, which the README already notes. In a hosted service each break is an outage that someone has to fix, often within hours.
4. **Allstar** already sells cloud-rendered CS2 clips and montages, from a free tier up to about $12 a month.

A hosted service does have one strong advantage. Today the app needs native Linux CS2, an NVIDIA card and a terminal. That covers about 4% of Steam users, against 93.7% on Windows. In the cloud, the Linux requirement is on your servers, so any CS2 player can use it, and you don't have to port the recording stack to Windows.

**Recommendation:** first spend a day measuring recording speed on one L4 machine, since every number below depends on it (see "Next step"). If it holds up, make a **hybrid** the first paid product. It would record on the player's own PC when it can and fall back to cloud recording as the premium tier. The Steam-account and music questions need answers before any full cloud launch.

---

## 1. What the pipeline does, and where the time goes

From the code (`app.py` `/start` and `/export`, `csdm.py`, `moves.py`, `edit.py`):

| Step | Where | Cost driver | Source |
|---|---|---|---|
| Fetch matches (`csdm dl-valve`) | Steam client of the **local user** | ~100 MB per demo, network | `csdm.download_latest` |
| Analyse demo (`csdm json`), find clips | CPU | seconds per demo | `csdm.analyse`, `find_clips` |
| Plan video (`edit.draft`) | CPU | milliseconds | `app.choose` |
| **Record chosen clips in CS2** | **GPU + Steam login** | **25 s per CS2 launch + 5 s per recorded second**; ~1 GB raw frames per second on the CS2 drive | measured, `csdm.record` |
| Gun cam shots | GPU, separate CS2 launch at 128 fps | +25 s launch, 6.5 s per second, 15 s camera planning | measured, `csdm.record` |
| Study clips (outline, SAM gun cutout, flash) | **CPU torch** | ~15 s per clip, 550 MB of models | README, `moves.study` |
| Small preview copies | ffmpeg + NVENC | a few seconds per clip | `edit.make_preview` |
| Editing, transitions, timeline | **The browser (WebGL)** | none on a server | `ui/app/utils/preview.js` |
| Export | Python per-frame + ffmpeg NVENC, 4 threads | about real time per format (estimate) | `edit.render` |

Three things in this design keep server costs low:

- **Recording is lazy.** Only the clips the plan actually uses get recorded (`to_record(best["clips"])`), and each recording is cached by demo, player, ticks and camera (`csdm.clip_path`).
- **Editing costs nothing.** The preview runs in WebGL from the same numbers the export uses, so a user can try ten timelines for free. Only Export uses a server.
- **Recordings are content-addressed.** A clip for (demo, player, ticks, camera) is the same for everyone, so it can be cached and deduplicated.

The expensive part is recording, and it happens **before** the user sees anything. A free trial video therefore costs the full recording price. This shapes the free tier (section 5).

## 2. Machine time per video

Assumptions. Measured figures are from code comments; the clip and match counts are estimates. A video stops at the first point past 61 s (`MIN_SECONDS`), so it is usually 61–70 s. Clips run from 3 s before the first kill to 2 s after the last (`LEAD`, `TAIL`), about 7.5 s on average, and give roughly 5.5 s of output each after speed ramps. That works out to about 12 clips and 90 s of recorded footage. With 2–3 qualifying clips per match, those 12 clips come from about 4 matches, so CS2 starts 4 times. The Velocity and Cinematic presets give the drop clip a gun-cam shot by default.

| Video | Clips | Recorded s | Matches | Gun cam | Record | Study | Preview | Export | **Total** |
|---|---|---|---|---|---|---|---|---|---|
| Light | 10 | 70 | 3 | none | 7.1 min | 3.5 | 1.0 | 1.5 (1 format) | **13 min** |
| Typical | 12 | 90 | 4 | 1 × 8 s | 10.7 min | 4.3 | 1.2 | 4.5 (1.5 exports × 2 formats) | **21 min** |
| Heavy | 16 | 120 | 6 | 2 × 8 s | 15.3 min | 6.0 | 1.6 | 6.0 | **29 min** |

These are dev-machine minutes. The model multiplies them by a hardware factor (an estimate that still needs measuring): 1.3 for a 4-vCPU L4, 1.6 for a T4, 1.0 for Hetzner's desktop i5-13500. Hourly machines also get 25% added for boot time, idle tails and spot interruptions.

## 3. GPU prices (snapshots from mid to late 2026; check before budgeting)

| Machine | GPU | $/hour | Notes |
|---|---|---|---|
| AWS g6.xlarge | L4 24 GB, 4 vCPU, 250 GB NVMe | 0.805 on-demand, ~0.35 spot | Local NVMe matters: about 1 GB of raw frames per recorded second |
| AWS g4dn.xlarge | T4 16 GB, 4 vCPU, 125 GB NVMe | ~0.53 on-demand | Older GPU; spot price not verified |
| GCP g2-standard-4 | L4, 4 vCPU | 0.71 on-demand, 0.28 spot (Google's page) | Third-party trackers disagree on spot |
| Hetzner GEX44 | RTX 4000 SFF Ada 20 GB, i5-13500, 2 × 1.92 TB NVMe | €184–232/month (~$272) + setup | ~$0.37/h when busy around the clock; no spot interruptions |
| Vast.ai / RunPod community | RTX 3060 / 4070 | 0.05–0.35 | **Do not use.** Steam credentials and user demos would sit on strangers' machines |

## 4. Cost per video

Compute plus about $0.02 storage and egress (Cloudflare R2-style, no egress fees) and $0.01 for downloading and analysing demos on small CPU machines.

| Machine | Typical | Light | Heavy |
|---|---|---|---|
| GCP L4 spot | **$0.19** | $0.13 | $0.25 |
| AWS g6 L4 spot | **$0.23** | $0.15 | $0.30 |
| Hetzner GEX44, 85% busy | **$0.18** | $0.13 | $0.24 |
| Hetzner GEX44, 60% busy | $0.24 | $0.17 | $0.33 |
| AWS g4dn T4 on-demand | $0.39 | $0.26 | $0.54 |
| AWS g6 L4 on-demand | $0.48 | $0.32 | $0.66 |

Other costs per video, all small: clips at 1080p120 come to about 450 MB, previews about 50 MB, and finished videos about 200 MB for both formats. Kept for 30–90 days on R2, that is about $0.01. On S3 with egress it is about $0.03–0.04. Demo downloads are ingress and free.

**Capacity:** one GEX44 at 60% busy makes about 1,270 typical videos a month, which serves about 420 subscribers at 3 videos each. Demand peaks in evenings and at weekends, so a sensible setup is dedicated servers for the base load and spot machines added at peaks.

## 5. Per-subscriber economics

How many videos a player can make is limited by their highlights. One video uses about 12 multi-kill clips, roughly 4–5 matches' worth. Clips are used up once their video is published. A casual player (15 matches a month) can make about 3 videos, an active one about 8.

At **$5.99 a month** with monthly card fees (2.9% + $0.30):

| User | Compute + storage | Card fee | Left | Margin |
|---|---|---|---|---|
| 3 videos at $0.22 | $0.66 | $0.47 | $4.86 | 81% |
| 8 videos at $0.30 | $2.40 | $0.47 | $3.12 | 52% |
| 20 videos at $0.30 (e.g. smurfing, many accounts) | $6.00 | $0.47 | −$0.48 | −8% |

What follows from this:

- **Cap or meter.** "Unlimited" fails for the heaviest users. Use a video allowance, or credits priced per recorded second.
- **Annual billing** cuts the card fee from about 8% of revenue to about 3%.
- **App store billing** (15–30%) would cost more than the compute. Take payment on the web.
- **Keep the free tier small.** One free video costs about $0.20, all of it spent before the user sees a preview. With 10 free users per paying one, that is about $2.20 per subscriber, and margin falls from 81% to about 45%. Better options: one watermarked 720p video, or a free trial gated on linking a payment method.
- **Break-even on infrastructure** (one dedicated GPU server, API/DB/ingest machines, storage and monitoring, about $372 a month) is about **77 subscribers**. That excludes your time, which is the real cost (section 7).

**Market anchor:** Allstar's upgrade page lists Pro at $2.49/month (100 clips) and Unlimited at $11.24/month. App Store listings show $0.99 / $5 / $12 tiers, and the free tier is reported at 5 clips a month. Allstar has a montage feature. Price against finished, beat-cut, TikTok-ready videos of 61 s or more (long enough for TikTok's creator rewards), not against single clips.

## 6. Making it cheaper (in order of payoff vs effort)

1. **Run the study on the GPU.** `requirements.txt` pins CPU torch to avoid gigabytes of CUDA libraries, which is right locally but not on a GPU server. CUDA torch cuts about 2.5 minutes from a typical video (21 → 18 dev minutes).
2. **Spot machines plus one dedicated base server.** On-demand machines cost about twice as much per video.
3. **Export one format by default**, and the second only when asked. Saves about 2 minutes.
4. **Keep CS2 running between matches.** At present every batch starts and closes CS2 through CS Demo Manager, 25 s each time, about 2 minutes per typical video. A recorder that loads the next demo into a CS2 that is already running would remove that, but it means moving away from `csdm video`.
5. **Record 120 fps only where it is slowed down.** The 120 fps source exists for kill speeds below 0.5×. Dead time sped up 4× doesn't need it. Recording those stretches at 60 fps halves raw frames there, but costs an extra launch unless (4) is done first.
6. **Several CS2s per GPU.** An L4 has 24 GB of VRAM and CS2 needs a few GB. On a g6.4xlarge (16 vCPU), 2–3 containers could share one GPU. Each needs its own Steam account, which makes risk 1 bigger.
7. **Windows workers with HLAE**, which sends frames straight to FFmpeg instead of writing about 1 GB per second to disk first. This would probably be the largest speed-up, but it means Windows licences and a second recording path.

With 1–3 done, a typical video is about $0.15 on spot machines. With 4–7 as well, around $0.10.

## 7. Code review: what has to change before this runs as a service

Single-user, local-machine assumptions (all fine for the local app as it is):

| Where | Assumption | In a service |
|---|---|---|
| `csdm.steam_id`, `cfg_dir` | The player is whoever last signed in to Steam on this PC | The player comes from the request. Recording runs as a **service** Steam account, so the player's own SteamID is only used in `playerCameras` |
| `csdm.download_latest` (`csdm dl-valve`) | The user's own Steam client fetches their matches | User gives SteamID + match-history auth code + one share code. Poll `ICSGOPlayers_730/GetNextMatchSharingCode`; a GC-connected bot account turns codes into demo links. Codes expire after 30 days, so poll regularly |
| `edit.FEED_*`, `moves.GUN_AREA` | Measured with "this machine's" HUD and viewmodel | Easier in the cloud: you control the recording config, so these really are constants |
| `restore_settings`, `backup_settings`, `hide_from_friends`, `gameinfo.gi` edits, `pactl` null sink | Protects a real person's CS2 install and Steam status | Not needed in throwaway containers; keep the audio sink (PulseAudio/PipeWire in the image) |
| `app.local_only`, Flask, one `worker` thread, in-memory `jobs` / `unplayable` / `no_camera` | One user, one machine, state lost on restart | Auth, a real queue (e.g. Redis or SQS) with separate pools for ingest, record, study and render, and state in a database |
| `data/` layout | One user's files | Per-tenant prefixes in object storage. Recordings can stay shared, keyed by demo, player, ticks and camera |
| `record()` disk budget (`min(80, free − 10)` GB on the CS2 drive) | A desktop SSD | CS2 (~60 GB) must be on local NVMe. Restoring it from a snapshot at boot is slow unless pre-warmed; build a new image after each CS2 update |
| `app.download_music` (yt-dlp) | Personal use | **Remove.** Use uploads with a takedown process, and a licensed catalogue (Epidemic Sound has a partner API with custom pricing) or royalty-free tracks |
| Models fetched at first use (`torch.hub`, beat-this) | One-off download | Include them in the image |

What carries over unchanged: planning and rendering (`edit.py`), transitions (`moves.py`, `flight.py`), gun cam (`guncam.py`), the browser preview, and the `Blocked` versus failure split, which maps directly onto retry rules.

## 8. Risks, in order

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Valve bans the service Steam accounts or datacenter IPs. The SSA restricts automation and grants a "personal, non-commercial" licence | Medium | Stops the service | Keep the number of accounts small; have a local-recording fallback; ask Valve before scaling |
| Copyright claims over music | High if yt-dlp stays | Takedowns, legal costs | Licensed or royalty-free catalogue; uploads with DMCA process |
| CS2 updates break demos or CS Demo Manager | Certain, several times a year | Outages until fixed | Pin versions, run nightly test renders against a set of demos, automate image rebuilds |
| Valve's video rules: monetising on YouTube/TikTok is allowed, but "you can't sell or license your videos to others for a payment" | Low to medium | A grey area for selling rendered videos | Charge for the tool, not the footage; Allstar and Medal operate openly |
| FACEIT demos need FACEIT's Downloads API, which is applied for (about 30 days) and has been charged for | Certain, if offered | Cost, delay | Launch with Valve matchmaking and Premier only, plus manual upload |
| Competition from Allstar | Certain | Pressure on price | Sell what is different: beat-cut timing, transitions from the match itself, gun cam, vertical with killfeed, at least 61 s |
| Spot interruptions mid-recording | Medium | Lost work | Batches are per match; retry the match. A dedicated base server absorbs most load |

## 9. Business models compared

| Model | Cost per video | Who can use it | Steam / music risk | Engineering |
|---|---|---|---|---|
| **A. Fully cloud SaaS** | $0.15–0.30 | Everyone, any OS, any PC | Highest: service accounts, you host renders | Multi-tenant rewrite, recorder fleet |
| **B. Paid desktop app** (Windows port) | ~$0 | Players with a decent GPU | Lowest: their own account and their own music | Windows port (CS Demo Manager already supports Windows with HLAE), per-machine HUD calibration |
| **C. Hybrid**: local agent records, the cloud does the rest; cloud recording as premium | ~$0.02–0.08 local (less if export also runs locally), $0.15–0.30 cloud | Everyone | Low for local users | Agent + cloud; still needs the Windows port |

**C** gives the best margins, needs the smallest Steam-account fleet, and keeps the "works on any PC" pitch as a paid upgrade.

## Next step: a one-day benchmark that fixes the main uncertainty

All cost figures come down to machine seconds per recorded second on cloud hardware, and that has only been measured on the dev machine.

1. Start one g6.xlarge (L4) and, if possible, one GEX44. Install Steam, CS2 on the NVMe drive, gamescope, NVIDIA Vulkan and CS Demo Manager. Sign in with a test Steam account.
2. Record the same 3 demos and 12 clips with `csdm.record` as it is. Note launch time, seconds per recorded second, and raw-frame disk throughput.
3. Run `moves.study` with CPU torch and with CUDA torch, and time an export of both formats.
4. Put the measured numbers into `docs/cost_model.py` (`LAUNCH_S`, `POV_S_PER_S`, the machine `factor`) and rerun it.

Cost: under $10 of machine time.

## Sources

- AWS g6.xlarge prices: [DoiT](https://www.doit.com/compute/spot/us-east-1/g6.xlarge), [Holori](https://calculator.holori.com/aws/ec2/g6.xlarge/us-east-1); g5: [DoiT](https://www.doit.com/compute/spot/us-east-2/g5.xlarge); g4dn: [OpsLyft](https://www.opslyft.com/blog/aws-gpu-pricing)
- GCP: [Google accelerator-optimized pricing](https://cloud.google.com/products/compute/pricing/accelerator-optimized?hl=en), [Holori g2-standard-4](https://calculator.holori.com/gcp/vm/g2-standard-4)
- Hetzner GEX44: [product page](https://www.hetzner.com/dedicated-rootserver/gex44/), [launch release](https://www.hetzner.com/press-release/new-gpu-server), [price adjustment](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/)
- Marketplaces: [computeprices.com RTX 3060](https://computeprices.com/providers/vast/gpus/rtx-3060), [Spheron RunPod vs Vast.ai](https://www.spheron.network/blog/gpu-cloud-pricing-comparison-runpod-vs-vastai-2026/)
- Allstar: [upgrade page](https://allstar.gg/upgrade), [App Store](https://apps.apple.com/us/app/allstar-gg/id6476161266), [Callup comparison](https://callup.gg/compare/callup-vs-allstar), [CS2 FAQ](https://help.allstar.gg/hc/en-us/articles/17552790931735-CS2-FAQ), [montages](https://help.allstar.gg/hc/en-us/articles/12075547684375-How-can-I-make-a-montage-in-Allstar), [Leetify on Allstar's paid model](https://leetify.com/blog/get-leetify-highlight-rewards)
- Steam: [Subscriber Agreement](https://store.steampowered.com/subscriber_agreement/), [match history API](https://developer.valvesoftware.com/wiki/Counter-Strike:_Global_Offensive_Access_Match_History), [Leetify on share codes](https://leetify.com/blog/share-codes/), [cs-demo-downloader](https://awesome.ecosyste.ms/projects/github.com%2Fclaabs%2Fcs-demo-downloader), [csgo-sharecode](https://www.github.com/akiver/csgo-sharecode)
- Steam survey: [GamingOnLinux, October 2026](https://www.gamingonlinux.com/2026/11/steam-survey-october-2026-shows-an-uptick-for-the-linux-user-share/)
- Valve video rules (secondary): [GamesRadar](https://www.gamesradar.com/games/grand-theft-auto/youtube-smacks-down-valves-beloved-counter-strike-2-skins-and-potentially-crushes-gta-6-videos-in-new-content-restrictions-against-gambling-mass-violence-and-realistic-human-characters)
- FACEIT: [Downloads API](https://docs.faceit.com/getting-started/Guides/download-api), [Esports Insider on Leetify and FACEIT](https://esportsinsider.com/?p=151233)
- CS Demo Manager licence (MIT): [GitHub](https://www.Github.com/akiver/cs-demo-manager)
- Music: [Epidemic Sound partner API](https://developers.epidemicsound.com/docs/)

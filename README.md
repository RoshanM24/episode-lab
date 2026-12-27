# Episode Lab — Robot Episode Quality Explorer

Episode Lab helps robotics teams decide which recordings to keep. Import CSV logs with named camera videos, scan for timing gaps, missing signals, abrupt signal changes and possible blur, then jump to the flagged frames. Compare predicted actions with recorded commands, save review decisions and export reports or copy selected recordings locally.

[![LeRobot SO101 pick-and-place, side camera at frame 101](static/robot-poster.jpg)](sample/0-side.mp4)

*Episode 000, frame 101. LeRobot, Apache-2.0.* [Side video](sample/0-side.mp4) · [Top video](sample/0-up.mp4) · [Matching CSV](sample/0.csv) · [Attribution](sample/NOTICE.md)

## Run locally

Download the project ZIP and extract it, or use a checkout. From the folder containing `explorer.py`, use Python 3.9+ and a modern browser with H.264 playback. The local server uses the Python standard library. Optional video timing needs `ffprobe`, and blur also needs `ffmpeg` on PATH.

```sh
python3 explorer.py serve
```

Open [Episode Lab](http://127.0.0.1:8765/) and select **Analyze your data**, or go directly to the [workspace](http://127.0.0.1:8765/workspace). The muted LeRobot demonstration has a play/pause control. Reduced motion starts with a still. If playback is unavailable the page uses the still or a robot illustration. The demonstration never uses your imports. Stop with Ctrl+C. Use --port 9000 for another port.

## Try real robot data

Every checkout of this revision includes [four complete LeRobot pick-and-place episodes](sample/), with 982 signal rows and eight short 640 × 480 H.264 clips at 30 FPS. The [manifest](sample/manifest.csv) pairs each CSV with its top and side recordings. The default workspace opens these examples directly. You can also use the same files to try the importer.

1. With the default launch, select **Episode 000**. Click the second **Signal jump** to seek both cameras to frame 100. The shoulder lift command changes by about 7.24 units, above the default 6. Inspect the footage before deciding whether to keep it.
2. To try folder import, choose **Import → Choose batch folder** and select the extracted `sample` folder. Select only that folder. For a single recording, use **Import → Single episode** with `0.csv`, `0-up.mp4` and `0-side.mp4`. Use files with the same episode number.
3. In **Batch results → Configure checks**, enable duration, frame-drop evidence and camera blur. With default thresholds the four episodes produced 2, 9, 7 and 30 signal changes. If a decoder is missing, the affected checks show unavailable.
4. Click **Compare** to review signal traces, then **Keep**, **Review** or **Exclude** to record a local decision. **Export** produces text or JSON for one episode. Notes are opt-in. **Batch results → Export summary** includes decisions and pooled prediction errors.

![Shoulder lift command from all 303 logged frames, highlighting the 7.24-unit increase at frame 100](sample/shoulder.svg)

*Logged action from [Episode 000](sample/0.csv), plotted in native units. The marker identifies a review cue.*

The four built-in synthetic cases exercise signals without cameras. Try **Timing errors** and compare it with **Clean reference**.

## Try a synthetic batch

Choose **Import → Choose batch folder** and select [demo](demo/). The CC0 1.0 synthetic reference is clear. Review has four findings at default thresholds. Select a finding to inspect it, mark an episode **Keep**, then use **Batch results → Export summary**. JSON includes review decisions and pooled prediction metrics. Episode reports include per-frame evidence. Inspect exports for private names and paths before sharing.

In desktop Chromium browsers supporting the directory picker, **Copy kept data** streams original CSVs and recordings from the latest browser import into an empty destination with a new manifest and numbered IDs. Choose a separate folder outside the input. Only explicitly kept, analyzed entries are copied. The copy contains original bytes including embedded metadata. Discard partial copies after an interruption. Preserve source attribution separately. Browser decisions use CSV, title and recording metadata. Recheck footage after replacement, especially when size and modification time are preserved. Older browser notes use previous keys and require manual review in the earlier version.

```sh
python3 explorer.py check --batch demo --format json
python3 -m unittest
```

The local launch uses no AWS connection. Use the portal on a trusted single-user machine. Any process on that machine can access the running service. Stop it after review.

## Batch review

Use **Import → Choose batch folder** or launch a folder in place. The [batch guide](BATCH.md) covers named cameras, manifest validation, automated review, video timestamp evidence, sampled sharpness, duration limits and scale testing. See [measured performance and limitations](STRESS.md).

```sh
python3 explorer.py serve --batch sample --video --blur --duration --port 9000
python3 explorer.py check --batch sample --video --blur --duration --format json > review.json
```

## What was tested

| Input | Result |
|---|---|
| Four original LeRobot episodes | 982 rows, 1,956 camera intervals and 40 sharpness samples. All eight recordings decoded. |
| 50 test windows | The full cached side video was split into 238–239 frame segments across original episode boundaries. Synthetic logs produced 40 flagged windows and 10 clear controls. Ten duplicate-time cases also had unavailable duration. |

The upstream dataset contains 50 episodes. Only four complete logs were cached. The [window test](verify_local.py) checks processing and injected signals. It cannot validate the other 46 original episodes. It requires the full local side shard described in the [notice](sample/NOTICE.md), which is outside the distribution. With that shard available, run `python3 verify_local.py /path/to/side.mp4 ../windows` followed by `python3 explorer.py check --batch ../windows --duration --video --blur`. Use a new output folder and keep the source license and notice with derived recordings.

## Local collection and CLI

Import one UTF-8 CSV per episode via Import, optionally choosing any number of distinctly named local browser-playable videos. For command-line use pass multiple files after the command. The built-in library stays available in serve mode. Without files, check reports on all available cases.

```sh
python3 explorer.py check sample/0.csv sample/3.csv --step 8
python3 explorer.py check --format json > library.json
python3 baseline.py sample/0.csv > lag.csv
python3 explorer.py check lag.csv --format json > lag-report.json
python3 explorer.py serve lag.csv --port 9000
python3 -m unittest -v
```

The lag example derives from the [Apache-2.0 LeRobot sample](sample/NOTICE.md). Keep that notice with derived files. Open Evaluation on lag.csv. To see the same predictions with cameras, import lag.csv with sample/0-up.mp4 and sample/0-side.mp4. A file browser import is treated as local data without automatic provenance detection.

### File contract

```csv
timestamp,action.joint,state.joint,pred.joint
0,1,0.9,1.5
0.033333,2,1.8,2
0.066667,3,,2
```

Each row is a frame in original order. Use timestamps in seconds and one or more numeric action.NAME or state.NAME columns. Predictions require the matching action suffix. Use unique names with letters, digits, periods, underscores or hyphens. Empty cells and absent trailing fields count as missing. NaN and ±Inf are recorded as non-finite. Other malformed numeric fields fail import. Limits are 10,000 frames and 127 signals per episode, 12 MB per browser CSV and 16 MB per JSON request. Use smaller segments for dense, heavily flagged logs. Direct Parquet, ROS bags, live capture and multi-episode CSV are outside this importer.

Frame 0 maps to video time zero. Playback and nominal duration use frame index and FPS, independent of suspect logged timestamps. Use synchronized constant-rate files with one frame per row. The browser corrects playback drift above 75 ms and seeks the associated cameras on manual selection. Decoding, variable frame rates, mismatched lengths and camera clock offsets can affect alignment. Optional checks inspect sampled sharpness and per-camera timestamps. Camera synchronization is assumed.

### Rules and interpretation

- --fps 30 sets expected rate. Adjacent timestamps are checked in priority order. Absolute intervals at or below --epsilon 0 milliseconds are duplicates. Other negative intervals reverse time. Intervals above --gap 2 times the expected period are gaps. Remaining intervals outside --jitter 25 percent of the expected period are irregular.
- --step 6 flags absolute changes strictly greater than six native units between adjacent finite action or state samples. It is an illustrative shared threshold, uncalibrated for different joints, units or sampling rates. High rates of change can be intentional.
- --skip-missing and --skip-nonfinite suppress the corresponding notices. Invalid values still break adjacent comparisons and are never imputed. Frame numbers are zero-based. Reports give the triggering frame, signal, evidence, rule and caveat. Flags do not establish mechanical faults. A quiet report does not certify correctness.
- JSON CLI output is an array of report objects. A browser export is one object or text summary. Raw signals and footage are excluded. CLI reports have no access to browser notes.

### Prediction evaluation

For each supplied pred.NAME, subtract action.NAME on the same row. MAE averages absolute differences. RMSE is the square root of the mean squared difference. Pooled metrics weight every finite pair equally and can obscure channel differences. Only predicted channels are included. Invalid pairs are counted separately and zero valid pairs gives null. Align horizons, timestamps, units and normalization before importing. No resampling, task success, collision, safety or closed-loop evaluation is implied.

baseline.py predicts the previous logged action. Its first row has no history, so six blank predictions are expected on Episode 000. For 1,812 valid pairs the result is MAE 0.43577 and RMSE 1.01257. This measures short-term persistence. No VLA runs here. An optional extension is to use an existing local vision-language-action policy offline on the corresponding observations and task instruction, convert its outputs back to logged units, align the chosen action horizon and supply those pred.NAME columns. Keep any training and evaluation splits separate.

### Privacy and provenance

The server listens on IPv4 loopback only. Browser imports send CSV to that local Python process for analysis. Video imports use browser blob URLs for playback. Enabled video checks send selected media to temporary files on the same loopback server. Refreshing drops browser imports and rule changes. Review notes persist in local storage for the same browser and origin. Browser data clearing removes them. The service has no authentication, so use on a trusted machine. Optional real S3 mode sends listing and read requests through the server’s existing AWS environment. There is no S3 write-back, telemetry, model download or robot control. External source links are optional.

See [research](RESEARCH.md), [sample attribution and regeneration](sample/NOTICE.md) and the [dataset license](sample/LICENSE). Local FFmpeg tools are needed for optional camera analysis and clip regeneration.

### Before sharing

Keep recordings, credentials and exports outside the source tree. Inspect report text before sharing. Common credential patterns are masked, but identifiers, free text and paths can still be sensitive. Never enter credentials in notes or the portal.

The [sample inventory](sample/NOTICE.md) covers the included LeRobot files. Run `python3 -m unittest` to check the sample and reports. The dataset license covers the media. Decide on an application license separately.

In a Git checkout review `git status --short --untracked-files=all`, `git ls-files`, `git log --all --name-only --format=` and `git remote` locally. Inspect staged contents and scan history for secrets before publishing. Ignore rules cannot remove tracked files or past commits. Never upload a raw directory archive containing ignored files.

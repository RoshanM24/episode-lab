# Episode Lab — Robot Episode Quality Explorer

Review recorded manipulation episodes before training or evaluation. Runs offline on Python 3.9+ standard library and a modern browser with H.264 support. No packages, model, ROS, robot or camera needed.

```sh
python3 explorer.py serve
```

Open [Episode Lab](http://127.0.0.1:8765/) and select **Analyze your data**, or go directly to the [workspace](http://127.0.0.1:8765/workspace). The muted LeRobot demonstration has a play/pause control. Reduced motion starts with a still. If playback is unavailable the page uses the still or a robot illustration. The demonstration never uses your imports. Stop with Ctrl+C. Use --port 9000 for another port.

## Start offline

The distribution includes one [LeRobot side-camera clip and poster](sample/NOTICE.md). The four synthetic workspace cases run without any recordings. Open **Timing errors**, inspect a finding, then compare it with **Clean reference**. For a standalone CSV, use **Import → Example CSV**. The example is synthetic and unrelated to the home video.

This development folder also has an optional local four-episode LeRobot collection. Commands using `sample` as a batch require that collection including its manifest. For a fresh checkout, substitute your own [batch folder](BATCH.md) in local and fixture commands. The home page only shows the shoulder signal when the matching local log is present.

## Import sources

Choose a local folder on the recording computer or use the [optional read-only S3 workflow](S3.md) from a researcher’s computer. Local mode remains the default. Try the same S3 interface offline with a local batch and no AWS dependencies.

```sh
python3 explorer.py serve --s3-fixture sample --port 8780 --video --blur --duration
```

Open [the offline fixture portal](http://127.0.0.1:8780/workspace), then select **Import → S3 · Offline fixture → Preview prefix → Import and run checks**.

## Batch review

Use **Import → Choose batch folder** or launch a folder in place. The [batch guide](BATCH.md) covers named cameras, manifest validation, automated review, video timestamp evidence, sampled sharpness, duration limits and scale testing. See [measured performance and limitations](STRESS.md).

```sh
python3 explorer.py serve --batch sample --video --blur --duration --port 9000
python3 explorer.py check --batch sample --video --blur --duration --format json > review.json
```

## A first review with the optional four-episode sample

1. Open Episode 000. Click the second finding to seek both videos and the shoulder lift plot to frame 100. The command changed by about 7.24 native units. Inspect recorded motion before deciding how to curate it.
2. Compare Episode 003. Its 30 flags under the defaults warrant inspection. The table shows the fraction of distinct frames flagged, since several signals may change together. Plots use relative frame position and do not align task phases. Compare only compatible units and tasks.
3. Try Checks with a maximum step of 8. Episode 000 now has no flags. Restore defaults to continue. Settings affect the entire session. The public videos stay at 30 FPS even if you test a different expected rate.
4. Filter to Synthetic. Timing errors injects duplicate, reversed, irregular and gapped timestamps. Signal spikes adds a one-frame jump. Missing values inserts NaN and an empty cell. Clean reference is the control. These generated episodes have no cameras. Evaluation shows errors for a deliberately phase-shifted sinusoid.
5. Select Keep, Review or Exclude and enter a note. Select the same status again to clear it. Curation never deletes or edits the source. Episode exports offer opt-in notes. Batch summaries omit notes and include decisions. The episode list supports filtering, searching signals and notes, and sorting by total findings.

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

The server listens on IPv4 loopback only. Browser imports send CSV to that local Python process for analysis. Video imports use browser blob URLs for playback. Enabled video checks send selected media to temporary files on the same loopback server. Refreshing drops browser imports and rule changes. Local storage keeps notes by CSV content hash for the same browser and origin, with the episode title also included for batches. Browser data clearing removes them. The service has no authentication, so use on a trusted machine. Optional real S3 mode sends listing and read requests through the server’s existing AWS environment. There is no S3 write-back, telemetry, model download or robot control. External source links are optional.

See [research](RESEARCH.md), [sample attribution and regeneration](sample/NOTICE.md) and the [dataset license](sample/LICENSE). Local FFmpeg tools are needed for optional camera analysis and clip regeneration.

### Before sharing

Keep recordings, credentials and exports outside the source tree. Inspect report text before sharing. Common credential patterns are masked, but identifiers, free text and paths can still be sensitive. Never enter credentials in notes or the portal.

The only intended LeRobot files are `sample/0-side.mp4`, `static/robot-poster.jpg`, `sample/NOTICE.md` and `sample/LICENSE`. Run `python3 -m unittest` to verify the media hashes and embedded notices. Tests requiring the optional full collection skip when it is absent. The dataset license covers the media. Decide on an application license separately.

In a Git checkout review `git status --short --untracked-files=all`, `git ls-files`, `git log --all --name-only --format=` and `git remote` locally. Inspect staged contents and scan history for secrets before publishing. Ignore rules cannot remove tracked files or past commits. Never upload a raw directory archive containing ignored files.

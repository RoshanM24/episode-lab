# Batch review

See [read-only S3 import](S3.md) to use the same checks with a bucket and folder prefix, or test with a local fixture.

## Start here

From the project directory, run the portal with the optional local four-episode [LeRobot sample](sample/NOTICE.md) to try all three additional checks. For a fresh checkout substitute your own folder for `sample`. Only the home clip and poster ship with the application.

```sh
python3 explorer.py serve --batch sample --port 9000 --video --blur --duration
```

Visit [127.0.0.1:9000](http://127.0.0.1:9000/workspace). The scan starts when the page opens. For an unattended scan that does not require a browser, use the CLI instead.

```sh
python3 explorer.py check --batch sample --video --blur --duration --minimum 6 --maximum 12 --format json > review.json
python3 explorer.py check --batch sample --video --video_gap 1.75 --skip-jumps > review.txt
```

Write reports outside the input directory. Replace sample with your own folder path. The optional sample manifest references public files derived from lerobot/svla_so101_pickplace under [Apache-2.0](sample/LICENSE). Keep the [notice](sample/NOTICE.md) with derivatives. A batch is handled as local input, with no automatic source recognition.

### Portal workflow

1. In the regular portal, choose **Import → Choose batch folder**. Select the parent folder, not an individual episode directory. The browser may use the word “upload” for folder selection. Only local loopback is used. For large media sets, prefer serve --batch to read files in place.
2. The new group runs with current settings. By default, CSV timing, jumps, missing and non-finite checks run. Video, blur and duration are opt-in. Open **Batch results → Configure checks** to select checks for this group and run again. **Checks** in the main view runs over the workspace, including other imports and demo episodes. The run button shows the scope size. The last settings become the defaults for subsequent imports until refresh. Use **Stop** to stop scheduling work after active episodes finish.
3. **Batch results** shows the latest run, with search, filtering and pages of 50. Filter by issue or unavailable evidence, and select a completed row to inspect it. Use the episode sidebar for all imports, with pages of 40. **Metadata** includes per-camera check coverage. A finding seeks the plot and recordings, and highlights the relevant camera. A video frame number may differ from the nearest nominal CSV index.
4. **Export summary** saves JSON with run settings, episode statuses, finding types, coverage, unavailable reasons, errors and local curation. **Export** saves detailed text or JSON for one episode. CLI batch reports include detailed findings per episode. CLI batch validation errors local to an episode are in the output as invalid records. Check those statuses even when the command exits successfully. A malformed manifest structure aborts the run.
5. For individual files choose **Import → Single episode**. Select one CSV and any number of videos with distinct filename stems. No camera files are required. Batch notes are stored by CSV content and episode title at the current browser origin. Reusing both shares notes. Folder selections, scan results and rule changes are session-only. Reloading a server batch starts a new scan.

## Input layouts

**Simple folder.** Each immediate subdirectory is one episode. Supply exactly one signals CSV in the [existing format](README.md#file-contract). Camera names come from the filename without its last extension. Use hardware labels that are meaningful to reviewers.

```text
collection/
  yam-001/
    signals.csv
    left.mp4
    right.mp4
    top.mp4
  pick-002/
    log.csv
    overhead.mp4
    left_wrist.mp4
    right_wrist.mp4
    front.mp4
  signals-only/
    actions.csv
```

Hidden files are ignored in this mode. Unexpected nesting or loose files at the root require a manifest. Empty directories are invisible to browser directory pickers. Use an explicit manifest to catch missing expected episodes or cameras.

**Manifest.** Put UTF-8 manifest.csv at the root to override folder discovery. Each row binds an episode ID and CSV to one named recording. Use one row with both camera fields empty for a signals-only episode. Unlisted files are ignored.

```csv
episode,csv,camera,video
yam-001,logs/1.csv,left,video/camA/1.mp4
yam-001,logs/1.csv,right,video/camB/1.mp4
yam-001,logs/1.csv,top,video/camC/1.mp4
arm-002,logs/2.csv,,
```

Use relative paths with forward slashes and exact case. No absolute paths, parent traversal or symlinks in CLI input. In the browser, use a trusted folder without links. Names are unique within each episode ignoring case, up to 100 characters. IDs must map to a single CSV. Reused paths between episodes, repeated camera files, missing declared files and malformed signals produce invalid entries. The index validates the mapping, not the scene depicted. It cannot discover an omitted expected view without a declaration. Use different episode IDs across imports to keep reviews distinct.

## Reading results

A **flagged** episode has at least one review cue. **Unavailable** means an enabled measurement could not be completed. These counts overlap when an episode has both. **Clear** requires zero findings and no unavailable checks. **Disabled** means every check is off. **Invalid** means indexing or CSV evaluation failed. Stopped entries have no current verdict. No status certifies physical behavior, success or safety.

| Check | Measurement and default | Caveat |
| --- | --- | --- |
| CSV timing | Adjacent logged timestamps. Duplicate, reversed, gap above 2 periods, then jitter beyond ±25%. Use --fps, --epsilon, --gap and --jitter. | A pause or clock change can look like a gap. Invalid timestamps break comparisons. |
| Episode duration | --duration uses last minus first logged timestamp plus 1 / expected FPS. --minimum 6 and --maximum 12 include both ends, allowing 1 microsecond for rounding. | Requires finite, strictly increasing timestamps. One sample spans one period. The plot and transport instead use nominal frame count / FPS. |
| Frame-drop evidence | --video reads the first video stream's decoded presentation timestamps. Nonpositive intervals or intervals strictly above --video_gap 1.5 times the expected period are flagged. At 30 FPS this is 50 ms. | Variable-rate footage, editing or clock resets can produce similar intervals. Constant-rate transcoding can mask missing captures. No sensor counters are checked. |
| Possible blur | --blur tests variance of a four-neighbor Laplacian strictly below --sharpness 40. Sample the first frame, nearest quarter, midpoint, three-quarter and final frame, deduplicating indices. Area resize to 160 × 120 grayscale, exclude the border, use population variance. | This heuristic depends on texture, compression, illumination, motion and resolution. It can miss brief blur and flag uniform scenes. Calibrate on representative footage before using it for curation. |

Use --skip-timing, --skip-jumps, --skip-missing and --skip-nonfinite to disable CSV checks. Invalid pairs remain excluded from evaluation. A single expected FPS applies across the scan. Split mixed-rate collections into separate scans. Frame-drop evidence concerns recording timestamps only. Neither CSV gaps nor video anomalies confirm dropped frames.

Video event times are relative to the first presentation timestamp. CSV evidence uses logged time. Cameras are assumed to start together at CSV frame zero. Playback uses the nominal CSV timeline. Selecting a camera event seeks the media time directly and clamps the plot cursor to the nearest available nominal row. No clock calibration, cross-camera alignment or end-of-file loss inference is performed. Video coverage records all anomalous interval counts but retains detailed evidence for the first 50 per camera. Episode finding counts include only retained events.

## Operating limits

- Runtime uses Python's standard library. Camera checks need a local ffprobe, plus ffmpeg for blur. Decoding is limited to MOV/MP4-family and Matroska/WebM demuxers. Other recognized containers such as AVI can be associated but may be unavailable. Unsupported decodes, missing tools, absent recordings, timeouts and corrupt streams are reported as unavailable for enabled camera checks. Incomplete timestamps or fewer than two frames prevent a clear video timing verdict. Browser codec support is independent of offline decoding. H.264 MP4 is recommended for playback.
- The browser schedules up to three episodes at a time for a server batch and two for browser-selected files. It retains file references, summaries and camera measurements, fetches full signals on selection or comparison, and releases prior playback URLs. Browser-selected media is streamed to a temporary local file per active camera only when video analysis is enabled. Allow disk space for two such files. Server batches use paths and stream playback by byte range. CLI check processes one episode at a time, with up to three camera decoders. Keep inputs stable during review.
- A server batch keeps a process-local cache of presentation timestamps and sharpness scores capped at 2,048 files or 500,000 frames, whichever comes first. It retains no pixels. Threshold changes rescore those measurements. Evicted files, changed file identity, size or timestamps, and newly requested blur samples trigger fresh decoding. A restart clears the cache. This uses filesystem metadata, not a content hash. The browser folder picker reuses successful measurements only for the same selected file and unchanged camera settings. Refreshing or reimporting releases that association.
- Limits include 12 MB per batch CSV, 10,000 CSV rows, 16 MB per JSON request including escaping, 2 GiB and 20,000 decoded frames per analyzed camera, and 90 seconds per decoder invocation. A dense episode with many invalid cells may generate a large report. Long videos, high resolutions and many cameras increase scan time. Only the selected episode's cameras are mounted, so playback still depends on available hardware decoding capacity.
- No automatic uploads, downloads, installation, ML or remote inference. Use trusted local inputs. Run the CLI for long scans that should continue after closing the browser.

## Verification scope

See the [500-episode camera stress test](STRESS.md) for scan timing, memory, UI responsiveness, fixture generation and a separate check of the real LeRobot recordings.

An earlier mixed-coverage test exercised error handling with 500 entries in both CLI and server-backed browser. It used short generated logs (150 or 180 rows), one malformed CSV, seven reused public clips split across two episodes with four and three cameras, one corrupt clip and 497 entries without footage including the malformed CSV. With the three additional checks enabled, 50 episodes were flagged, 497 had unavailable measurements and one was invalid. The browser also completed a rerun at a higher blur threshold. This exercises indexing, scheduling, filtering and error isolation. It does not benchmark 500 fully filmed episodes or establish a memory or throughput guarantee.

A separate browser directory-picker run used two episodes and three clips, including a generated flat clip with a deliberate timestamp gap. Automated tests cover 500 CSV directories, variable camera counts, manifest errors, thresholds, missing metadata, disabled rules, actual media decoding when tools exist, and legacy behavior. Run python3 -m unittest -v from the project root.

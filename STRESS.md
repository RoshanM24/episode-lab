# Episode Lab local stress test

## Workload

Two first scans used separate server processes, one before the changes and one after. The browser connected over loopback using `serve --batch` with video timing, blur, duration and all default CSV rules enabled. Each scan ran through the portal's normal job queue. The same fixture directory was used in both runs. The in-process measurement cache started empty. The operating system disk cache was not flushed.

| Input | Quantity |
| --- | ---: |
| Three cameras, left, right and top | 250 episodes |
| Four cameras, adding wrist | 250 episodes |
| Six-second, 30 Hz signal logs | 90,000 rows |
| Individual 160 × 120 H.264 MP4 files | 1,750 |
| Expected decoded frames across camera streams | 314,950 |
| Sampled grayscale frames for blur | 8,750 |
| Total fixture on disk | 148 MiB |

There were three source clips. FFmpeg generated a moving test pattern and a flat gray scene. A copy of the moving clip omitted frame 90 while retaining the timestamp gap. Of the 1,750 files, 1,650 were regular, 50 were flat top views and 50 had gaps in left views. These were separate copies with distinct file identities. The application did not deduplicate matching file contents. The 100 injected cases belonged to different episodes. All signals were generated.

## How the measurements work

- A temporary instrumented copy of the page timed entry to completion of the scan function using performance.now(). This excludes fixture generation, server startup and initial catalog enumeration. Each first scan included six episode searches, six results searches and four filter changes through the browser.
- Input response is measured from capture of the input event until the second requestAnimationFrame callback, a proxy for a rendered update. This includes scheduling delay and excludes physical input and display latency. Frame intervals measure main-thread scheduling in the visible tab. They do not measure the playback frame rate of 1,750 streams. Only the selected episode mounts video players.
- Server peak resident memory comes from getrusage on macOS. Combined RSS was sampled approximately every 0.2 seconds for the server and direct decoder children, excluding the sampler. Sampling can miss transient peaks and add shared pages more than once. The browser metric is the highest performance.memory.usedJSHeapSize observed at animation callbacks. This is an estimate of JavaScript heap only, excluding browser native memory, graphics and decoder buffers. Do not sum these metrics into a system memory figure.
- Results describe individual local runs. User activity, browser scheduling and filesystem cache can affect them. They are not a throughput guarantee for distinct high-resolution robot videos, long episodes, slow disks, network mounts or browser folder-picker transfers.

## Recreate the workload

Use an empty temporary parent and the existing local Python and FFmpeg tools. No network access is needed.

```sh
scratch=$(mktemp -d)
python3 stress_fixture.py "$scratch/fixture"
python3 explorer.py serve --batch "$scratch/fixture" --video --blur --duration --port 9000
```

Visit [the local stress workspace](http://127.0.0.1:9000). Select Batch results and filter for Possible blur or Video timestamp. Change the blur threshold to 0 and run again to exercise cached rescoring. With this fixture, only the 50 timestamp episodes should remain flagged because the blur comparison is strictly below the threshold. This reproduces the workload. The test-only profiling hooks are excluded from the shipped portal.

## Measured synthetic results

| Metric | Baseline | Updated first scan |
| --- | ---: | ---: |
| Elapsed | 191.58 s | 114.27 s |
| Episodes per second | 2.61 | 4.38 |
| Server peak RSS | 20.9 MiB | 21.9 MiB |
| Sampled peak server + decoder RSS | 64.4 MiB | 89.0 MiB |
| Approximate JS heap peak | 15.0 MiB | 14.0 MiB |
| Input to second animation callback, median of 16 | 23.6 ms | 25.4 ms |
| Slowest of those 16 updates | 41.0 ms | 34.6 ms |
| 95th percentile animation interval | 17.7 ms | 17.7 ms |
| Longest animation interval | 635.5 ms | 38.2 ms |
| Animation gaps over 50 ms | 9 / 11,214 | 0 / 6,856 |
| Sidebar rendering function, 95th percentile | 2.2 ms | 1.4 ms |

Both runs processed all 1,750 cameras and found 50 episodes with low sampled sharpness and 50 with timestamp anomalies. Neither had unavailable or invalid episodes. The updated run took 40.4% less wall time, trading increased concurrent decoder memory for throughput. Its median input latency was slightly higher. The trials had the same scripted interactions but differed in foreground activity, including how long the results table remained open. The isolated long stall in the baseline cannot be assigned to a particular cause.

The implementation schedules three concurrent server-backed episodes, limits FFmpeg filter threads, calculates the same four-neighbor Laplacian with fewer Python indexing operations, and skips unchanged sidebar and table redraws. All 1,750 sets of timestamps and sample scores fit in the new bounded cache. Changing minimum variance from 40 to 0 in the same server process rescored the batch in **1.16 s**, producing 50 timestamp flags and zero blur flags. This is a warm rerun with no media decoding. Cache eviction or changing files will increase that time.

## Separate real recording check

The [local LeRobot sample](sample/NOTICE.md) contains four SO101 pick-and-place episodes, 982 logged frames and eight top/side clips derived from public recordings. The portal and CLI both completed the four-episode scan. All eight cameras had complete timestamp checks and five measured sharpness samples each. At the default thresholds no camera or duration findings were produced. Episodes 000–003 had 2, 9, 7 and 30 signal jumps respectively. These are review cues, not confirmed hardware faults. In the portal, seeking to the frame 100 shoulder-lift finding and playing to frame 219 showed both recorded views and the signal cursor advancing. This verifies basic playback, not calibrated sensor synchronization.

```sh
python3 explorer.py serve --batch sample --duration --video --blur --port 8771
python3 explorer.py check --batch sample --duration --video --blur --format json
python3 -m unittest -v
```

The real clips are separate from the scale fixture. No 500-episode collection of distinct real robot recordings was tested.

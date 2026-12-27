# Episode Lab sample recordings and signals — modified from LeRobot

Episode Lab modified LeRobot's [svla_so101_pickplace](https://huggingface.co/datasets/lerobot/svla_so101_pickplace) for demonstration. The [Apache-2.0 license](LICENSE) covers the source data. Keep this notice and license with redistributed samples. Application licensing is separate.

| Episode | CSV | Camera recordings | Global frames (inclusive) | Rows |
|---|---|---|---|---:|
| 000 | [0.csv](0.csv) | [top](0-up.mp4) · [side](0-side.mp4) | 0–302 | 303 |
| 001 | [1.csv](1.csv) | [top](1-up.mp4) · [side](1-side.mp4) | 303–568 | 266 |
| 002 | [2.csv](2.csv) | [top](2-up.mp4) · [side](2-side.mp4) | 569–798 | 230 |
| 003 | [3.csv](3.csv) | [top](3-up.mp4) · [side](3-side.mp4) | 799–981 | 183 |

Episode Lab plotted the 303 shoulder lift commands from 0.csv in [shoulder.svg](shoulder.svg) and highlighted frame 100. The project added [manifest.csv](manifest.csv) for folder import. Launch Episode Lab and select this folder in **Import → Choose batch folder**.

- [Top-camera source](https://huggingface.co/datasets/lerobot/svla_so101_pickplace/blob/f641879e22172be7e8161d5e6c1503c2d2feb657/videos/observation.images.up/chunk-000/file-000.mp4) · SHA-256 `73d93dae2091cb1b11995d17c34f67c1ec18db005e70acdf896d2307b47406d1`
- Dataset card at the cached revision — https://huggingface.co/datasets/lerobot/svla_so101_pickplace/blob/f641879e22172be7e8161d5e6c1503c2d2feb657/README.md
- Exact side-camera source — https://huggingface.co/datasets/lerobot/svla_so101_pickplace/blob/f641879e22172be7e8161d5e6c1503c2d2feb657/videos/observation.images.side/chunk-000/file-000.mp4
- Local cached side source SHA-256 — 3b0f30282b21764fad29d46f4133e66e303dfcb95803510c790ca53dfd2bfe50
- Episode Lab selected frames 0–302 inclusive, reset the timestamps to start at zero and transcoded AV1 to H.264 at 640 × 480, 30 fps, 10.1 seconds. The JPEG was extracted using a 3.35-second seek (frame 101). No footage was generated. The home page uses CSS to adjust display brightness, contrast and cropping.
- The cached source reproduced the local MP4 and JPEG byte for byte before attribution metadata was added. prepare_home.py adds MP4 and JPEG comments identifying the source and modifications. Final SHA-256 hashes follow.
- sample/0-side.mp4 — 4875522d6ebccb9b9136d71bea0f7fb5d4c4bc26e82542c7844f956e79e147f6
- static/robot-poster.jpg — 2b7decd97d403b074d24dd8442a2c197145d41ea6cd36aa0c7067fa09615205a

Redistribution under Apache-2.0 section 4 requires carrying a copy of the license, prominent change notices on modified files, relevant source notices and any applicable upstream NOTICE attributions. The cached dataset metadata declares apache-2.0. No separate upstream NOTICE appeared in the cached file list. No endorsement is implied. Preserve the embedded modification comments.

## Source and modifications

Source and credit — [LeRobot, lerobot/svla_so101_pickplace](https://huggingface.co/datasets/lerobot/svla_so101_pickplace), Apache License 2.0. See [LICENSE](LICENSE). Preserve attribution and license when redistributing derivatives. The dataset repository listed no separate NOTICE file at retrieval.

Repository revision observed and used for video downloads — f641879e22172be7e8161d5e6c1503c2d2feb657. Tabular data came from the Hugging Face datasets server default train split at retrieval, which was not revision-pinned. The first 982 rows span episodes 0–3, starting at global offsets 0, 303, 569 and 799. Task index 0. The dataset identifier says SO101 and the upstream robot_type field says so100_follower. Both labels are retained.

Modifications — selected four complete episodes, flattened the six action and six observation.state values into CSV columns using the published names without the .pos suffix, kept timestamps in seconds, omitted redundant indices. Split the two shared AV1 streams by contiguous global frame index at 30 FPS, transcoded to H.264 and made JPEG previews from side video at two seconds. No injected errors or prediction columns in these files. Frame association assumes one video frame per dataset row starting at zero. Camera exposure offsets weren't measured.

## Offline rebuild

For maintainers with the original cache, use a separate working copy. `python3 prepare.py /path/to/cache` replaces the sample files from the two shared shards named up.mp4 and side.mp4 and ten cached train-split JSON pages named 0.json through 900.json in steps of 100. Then run `python3 prepare_home.py` to tag the home clip and generate the poster. Tool versions can affect encoding and hashes. The [CSV logs](0.csv) preserve the source values and the format changes described above. Keep this notice alongside the CSVs.

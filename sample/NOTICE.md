# Episode Lab home media — modified from LeRobot

The only dataset assets selected for future Git inclusion are sample/0-side.mp4 and static/robot-poster.jpg. Both are modified derivatives of LeRobot's Apache-2.0 dataset. The Apache license in sample/LICENSE applies to this material. It does not set the license of the Episode Lab application.

- Dataset card at the cached revision — https://huggingface.co/datasets/lerobot/svla_so101_pickplace/blob/f641879e22172be7e8161d5e6c1503c2d2feb657/README.md
- Exact side-camera source — https://huggingface.co/datasets/lerobot/svla_so101_pickplace/blob/f641879e22172be7e8161d5e6c1503c2d2feb657/videos/observation.images.side/chunk-000/file-000.mp4
- Local cached source SHA-256 — 3b0f30282b21764fad29d46f4133e66e303dfcb95803510c790ca53dfd2bfe50
- Episode Lab selected frames 0–302 inclusive, reset the timestamps to start at zero and transcoded AV1 to H.264 at 640 × 480, 30 fps, 10.1 seconds. The JPEG was extracted using a 3.35-second seek (frame 101). No footage was generated. The home page uses CSS to adjust display brightness, contrast and cropping.
- The cached source reproduced the local MP4 and JPEG byte for byte before attribution metadata was added. prepare_home.py adds MP4 and JPEG comments identifying the source and modifications. Final SHA-256 hashes follow.
- sample/0-side.mp4 — 4875522d6ebccb9b9136d71bea0f7fb5d4c4bc26e82542c7844f956e79e147f6
- static/robot-poster.jpg — 2b7decd97d403b074d24dd8442a2c197145d41ea6cd36aa0c7067fa09615205a

Redistribution under Apache-2.0 section 4 requires carrying a copy of the license, prominent change notices on modified files, relevant source notices and any applicable upstream NOTICE attributions. The cached dataset metadata declares apache-2.0. No separate upstream NOTICE appeared in the cached file list. No endorsement is implied. Keep this notice, sample/LICENSE and both embedded modification comments with these assets.

## Additional local-only demonstration data

Source and credit — [LeRobot, lerobot/svla_so101_pickplace](https://huggingface.co/datasets/lerobot/svla_so101_pickplace), Apache License 2.0. See [LICENSE](LICENSE). Preserve attribution and license when redistributing derivatives. The dataset repository listed no separate NOTICE file at retrieval.

Repository revision observed and used for video downloads — f641879e22172be7e8161d5e6c1503c2d2feb657. Tabular data came from the Hugging Face datasets server default train split at retrieval, which was not revision-pinned. The first 982 rows span episodes 0–3, starting at global offsets 0, 303, 569 and 799. Task index 0. The dataset identifier says SO101 and the upstream robot_type field says so100_follower. Both labels are retained.

Modifications — selected four complete episodes, flattened the six action and six observation.state values into CSV columns using the published names without the .pos suffix, kept timestamps in seconds, omitted redundant indices. Split the two shared AV1 streams by contiguous global frame index at 30 FPS, transcoded to H.264 and made JPEG previews from side video at two seconds. No injected errors or prediction columns in these files. Frame association assumes one video frame per dataset row starting at zero. Camera exposure offsets weren't measured.

## Optional rebuild

Only for rebuilding the sample. Needs curl and FFmpeg with AV1 decoding and libx264. Run in the project root. Replaces sample CSVs, MP4s and thumbnails. The rows service may change, so verify the source revision before rebuilding.

```sh
cache=$(mktemp -d)
for i in 0 100 200 300 400 500 600 700 800 900; do
  curl -fLsS "https://datasets-server.huggingface.co/rows?dataset=lerobot%2Fsvla_so101_pickplace&config=default&split=train&offset=$i&length=100" -o "$cache/$i.json"
done
for v in up side; do
  curl -fLsS "https://huggingface.co/datasets/lerobot/svla_so101_pickplace/resolve/f641879e22172be7e8161d5e6c1503c2d2feb657/videos/observation.images.$v/chunk-000/file-000.mp4" -o "$cache/$v.mp4"
done
python3 prepare.py "$cache"
python3 prepare_home.py
```

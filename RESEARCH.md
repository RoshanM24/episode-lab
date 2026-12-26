# Choosing a hardware-free robotics utility

| Option | Useful question | Tradeoff |
| --- | --- | --- |
| Recorded episode quality explorer | Which samples deserve review before training or evaluating a policy? | Reproducible offline with cameras and actions. Logging anomalies alone cannot diagnose hardware or establish success. |
| Live camera logger | Did capture drop frames? | Good for acquisition, but needs camera permissions and a separate synchronized action source. |
| RGB-D trajectory evaluator | How far does a pose estimate drift? | The [TUM formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats) support timestamp association and pose references. This needs calibration, alignment and estimated trajectories and says little about manipulation actions. |

[LeRobot v3](https://huggingface.co/docs/lerobot/en/lerobot-dataset-v3) links tabular frames to shared videos through metadata. The [SO101 sample](https://huggingface.co/datasets/lerobot/svla_so101_pickplace) has 50 episodes, 11,939 rows, two views and six action channels at 30 Hz under Apache-2.0. Its viewer already handles playback and plots. Choose the explorer to connect actionable checks to frame evidence, compare episodes, quantify supplied action prediction errors and save local review decisions. Repository stars signal interest, not quality. Use recorded imports for collection so no camera, robot or ROS installation is required.

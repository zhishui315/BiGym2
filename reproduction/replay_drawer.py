"""用本地官方数据复现打开顶层抽屉的示范，并核对每一步。"""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

import mujoco
import numpy as np
from PIL import Image

from bigym.loco import make
from bigym.loco.demos import hub
from bigym.loco.eval import protocol_violations


def replay(demo_dir: Path, frames: Path | None) -> dict:
    env = make("drawer_top_open")
    renderer = None
    try:
        with patch.object(hub, "task_dir", return_value=demo_dir):
            episode = env.load_demo_episodes(1, decode_images=False)[0]

        seed = int(np.asarray(episode["seed"]).reshape(-1)[0])
        env.reset(seed=seed)
        inner = env.bigym.inner_env
        data = inner.data
        for name in ("qpos", "qvel", "ctrl", "act", "qacc_warmstart"):
            if f"init_{name}" in episode:
                getattr(data, name)[:] = episode[f"init_{name}"]
        mujoco.mj_forward(inner.model, data)
        data.qacc_warmstart[:] = episode["init_qacc_warmstart"]
        env.set_lowerbody_state(
            {
                key.removeprefix("lb_state."): value
                for key, value in episode.items()
                if key.startswith("lb_state.")
            }
        )
        violations = protocol_violations(env)

        # The recorded actions do not consume rendered observations.
        camera_inputs = inner.get_visual_obs()
        inner.get_visual_obs = lambda: camera_inputs

        if frames is not None:
            frames.mkdir(parents=True, exist_ok=True)
            if any(frames.glob("frame-*.png")):
                raise FileExistsError(f"帧目录已有输出，请使用空目录：{frames}")
            renderer = mujoco.Renderer(inner.model, height=480, width=640)
            camera = mujoco.MjvCamera()
            camera.lookat[:] = data.qpos[:3] + [0.25, 0.0, 0.28]
            camera.distance = 2.2
            camera.azimuth = 128
            camera.elevation = -16

        frame_count = 0
        qpos_exact = 0
        lowerbody_exact = 0
        max_position_error = 0.0
        actions = episode["action"].astype(np.float32)
        for step, action in enumerate(actions[1:], start=1):
            timestep = env.step(action)
            recorded_qpos = episode["full_qpos"][step]
            qpos_exact += int(np.array_equal(data.qpos, recorded_qpos))
            max_position_error = max(
                max_position_error, float(np.max(np.abs(data.qpos - recorded_qpos)))
            )
            lowerbody = env.bigym.get_last_lowerbody_control_info()["lowerbody_action"]
            lowerbody_exact += int(
                np.array_equal(lowerbody, episode["lowerbody_action"][step])
            )
            if renderer is not None and step % 2 == 1:
                renderer.update_scene(data, camera=camera)
                renderer.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = False
                Image.fromarray(renderer.render()).save(
                    frames / f"frame-{frame_count:06d}.png"
                )
                frame_count += 1
            if timestep.last():
                break

        return {
            "task": env.task_name,
            "seed": seed,
            "recorded_actions": len(actions) - 1,
            "replayed_actions": step,
            "exact_qpos_steps": qpos_exact,
            "exact_lowerbody_steps": lowerbody_exact,
            "max_abs_qpos_error": max_position_error,
            "success": env.episode_succeeded() and not env.episode_fell(),
            "fell": env.episode_fell(),
            "protocol_violations": violations,
            "onboard_camera_rendered_each_step": False,
            "rendered_frames": frame_count,
            "frame_rate_hz": 25,
            "substrate": env.substrate_fingerprint(),
        }
    finally:
        if renderer is not None:
            renderer.close()
        env.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo_dir", type=Path, help="本地 drawer_top_open 数据目录")
    parser.add_argument("--frames", type=Path, help="保存第三人称图像序列的空目录")
    parser.add_argument("--report", type=Path, help="JSON 报告路径")
    args = parser.parse_args()
    result = replay(args.demo_dir.resolve(), args.frames)
    report = json.dumps(result, indent=2, ensure_ascii=False)
    if args.report is not None:
        args.report.write_text(report + "\n", encoding="utf-8")
    print(report)
    if not result["success"] or result["protocol_violations"]:
        raise SystemExit(1)
    if (
        result["exact_qpos_steps"] != result["replayed_actions"]
        or result["exact_lowerbody_steps"] != result["replayed_actions"]
    ):
        raise SystemExit(2)


if __name__ == "__main__":
    main()

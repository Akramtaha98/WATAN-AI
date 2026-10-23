# Dedicated H200 vision service

`deploy/vision_service.py` provisions Qwen/Qwen2.5-VL-3B-Instruct with the installed vLLM 0.30 launcher. It isolates physical GPU 1 by UUID, binds localhost:8092, and serves `watan-vision`. GPU availability is rechecked at each start; explicit CUDA and Slurm assignments are respected.

Install the script as `~/.warisan/vision/vision_service.py` with private directory/file permissions. Run it using `~/vllm_env/bin/python`, with action `start --gpu 1 --gpu-fraction 0.25`, followed by action `wait`. Actions `status`, `smoke` and `stop` inspect, test or stop only this service. The detached supervisor survives SSH logout and permits three startup/recovery attempts; it does not automatically start after a machine reboot.

The private API key is generated in `~/.warisan/vision/api-key` with mode 600 and passed through the child environment, never command arguments. Logs are `supervisor.log` and `model.log` in that directory. Do not publish the key or environment dumps.

The launcher uses the vLLM module entry rather than the text watchdog's broadly matched `vllm serve` command. PID ownership, Linux process start time and a private instance marker protect stop/restart operations. The text model, existing API and tunnels are not restarted.

Readiness requires the named model in authenticated `/v1/models`. The smoke test verifies unauthenticated access is rejected, asks the same question about different red and blue images, and checks the text endpoint remains healthy with the same process identity. These are provisioning checks, not an image-accuracy benchmark.

After native smoke success, the candidate API must separately be running the multimodal PR #4 code and configured privately with `VISION_BASE_URL=http://127.0.0.1:8092/v1`, `VISION_MODEL=watan-vision` and `VISION_API_KEY` loaded from the key file. Never put that key in frontend configuration. See ../conversational-ui/INTEGRATION.md. Model provisioning alone does not activate website uploads.

## Native diagnostic evidence

User-provided H200 results: supervisor 1497394, vision PID 1497397, endpoint UP; text healthy with unchanged identity. Red controls passed at 64, 224 and 448 pixels. Blue failed at 64 pixels (black) and passed at 224 and 448 pixels. This is 5/6 controls, not a full accuracy pass. The service smoke now covers both 224 and 448 pixel controls and explicitly reports the 64 pixel limitation. Website acceptance of tiny images requires additional validation or rejection; no universal accuracy or production-readiness claim follows from these results.

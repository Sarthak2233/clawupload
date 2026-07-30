import sys
import subprocess
import os
import argparse

def start_server(port=8020, model="tts_models/multilingual/multi-dataset/xtts_v2", device="cuda"):
    """
    Wrapper to start the XTTS v2 FastAPI server.
    This script is intended for non-Docker environments like Google Colab or bare-metal GPU servers.
    It can also run on CPU if 'cuda' is not available.
    """
    print("═══════════════════════════════════════════════════════════════")
    print("ClawUpload - XTTS v2 Standalone Server")
    print("═══════════════════════════════════════════════════════════════")

    try:
        import TTS
        from TTS.utils.manage import ModelManager
        print(f"✔ TTS Library found (version: {TTS.__version__})")
    except ImportError:
        print("✘ TTS library not found. Installing...")
        # Note: In Colab, you might need to restart the runtime after this
        subprocess.check_call([sys.executable, "-m", "pip", "install", "TTS", "fastapi", "uvicorn", "python-multipart"])
        print("✔ Installation complete. Please restart runtime if in Colab.")
        return

    # Check for device availability
    import torch
    if device == "cuda" and not torch.cuda.is_available():
        print("⚠ CUDA not detected. Falling back to CPU (slower).")
        device = "cpu"
    else:
        print(f"✔ Using device: {device}")

    # The command to start the official XTTS v2 streaming server
    # It will automatically download weights on first run
    cmd = [
        sys.executable, "-m", "TTS.server.server",
        "--model_name", model,
        "--port", str(port),
        "--use_cuda", "true" if device == "cuda" else "false"
    ]

    print(f"Starting server on port {port}...")
    print(f"Model: {model}")
    print("Note: This may take several minutes on the first run to download model weights (~3GB).")
    
    try:
        # We use Popen so it doesn't block if we want to run other things, 
        # but here we'll wait for it.
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\nStopping XTTS server...")
    except Exception as e:
        print(f"Failed to start server: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start XTTS v2 Standalone Server")
    parser.add_argument("--port", type=int, default=8020, help="Port to run the server on")
    parser.add_argument("--model", type=str, default="tts_models/multilingual/multi-dataset/xtts_v2", help="Model name")
    parser.add_argument("--device", type=str, default="cuda", choices=["cuda", "cpu"], help="Device to use")
    
    args = parser.parse_args()
    start_server(port=args.port, model=args.model, device=args.device)

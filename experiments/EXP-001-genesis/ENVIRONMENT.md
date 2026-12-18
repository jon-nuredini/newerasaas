# Environment observations

- PowerShell 7.6.9, Windows build 26300, x64. Operating system marketing edition was not verified: CIM access was denied.
- Node 24.13.1, npm 11.8.0; Python 3.13.12; Rust 1.93.1 and Cargo 1.93.1.
- Visual Studio Build Tools 2022 17.14.27 with x86/x64 C++ tools located by vswhere. WebView2 Runtime 159.0.4402.55 found in uninstall registry.
- Runtime-reported available memory 33,752,997,888 bytes; this is not an independent installed physical RAM measurement. GPU inspection via CIM failed due to access denial; `nvidia-smi` reports NVIDIA GeForce RTX 5070 Laptop GPU, 8151 MiB.
- No running process matching Ollama, LM Studio or Llama, no discovered Ollama/LMS CLI, and no observed listener on ports 11434, 1234, 8080 or 8000. This is not proof no runtime is installed or configured elsewhere. No documented live inference endpoint or model was established.
- npm, pip and Cargo downloads/caches and the Python virtual environment are isolated within the experiment directory. Existing system Python was used for the initial test run; tests were also repeated using the experiment virtual environment.

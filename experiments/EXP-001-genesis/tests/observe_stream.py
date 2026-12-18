import time
import httpx

started = time.perf_counter()
chunks = []
with httpx.stream('POST', 'http://127.0.0.1:8765/stream', json={'provider': 'mock', 'message': 'hello'}) as response:
    for chunk in response.iter_text():
        chunks.append((round((time.perf_counter() - started) * 1000, 1), chunk))
print('status:', response.status_code, 'chunks:', chunks)

import statistics
import time
import httpx

with httpx.Client(base_url='http://127.0.0.1:8765', timeout=3) as client:
    latency = []
    first = []
    for _ in range(5):
        start = time.perf_counter()
        assert client.get('/health').status_code == 200
        latency.append(round((time.perf_counter() - start) * 1000, 2))
        start = time.perf_counter()
        with client.stream('POST','/stream',json={'provider':'mock','message':'synthetic'}) as response:
            assert response.status_code == 200
            next(response.iter_bytes())
            first.append(round((time.perf_counter() - start) * 1000, 2))
    print('health_ms',latency,'median',statistics.median(latency))
    print('first_chunk_ms',first,'median',statistics.median(first))
    try:
        client.post('/stream',json={'provider':'mock','message':'synthetic','scenario':'slow'},timeout=0.3)
        raise AssertionError('Expected timeout')
    except httpx.ReadTimeout:
        print('slow_request_timeout: PASS')

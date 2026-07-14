import time

import requests

base = 'http://127.0.0.1:8001'


def wait_for_server(url: str, attempts: int = 15, delay_seconds: float = 1.0) -> None:
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, timeout=5)
            if response.status_code < 500:
                print(f'Server ready on attempt {attempt}')
                return
        except requests.RequestException as exc:
            last_error = exc
        time.sleep(delay_seconds)
    raise RuntimeError(f'Server did not become ready: {last_error}')


wait_for_server(base + '/docs')
print('Posting crawl...')
r = requests.post(base + '/crawl', json={'url': 'https://en.wikipedia.org/wiki/History_of_India'}, timeout=300)
print('Crawl status:', r.status_code)
print(r.text[:1000])

if r.status_code != 200:
    raise SystemExit('Crawl failed')

print('Waiting 2s for indexing...')
time.sleep(2)
print('Posting search for "India"...')
r2 = requests.post(base + '/search', json={'query': 'India'}, timeout=120)
print('Search status:', r2.status_code)
print(r2.text[:2000])

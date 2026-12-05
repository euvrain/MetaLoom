"""Thin Riot API client with rate limiting and retries.

Dev/personal key limits: 20 requests / 1 s and 100 requests / 2 min.
A sliding-window limiter keeps us under both; 429s honor Retry-After;
5xx and network errors retry with exponential backoff.
"""
import collections
import os
import time

import requests

LIMITS = [(20, 1.0), (100, 120.0)]  # (max requests, window seconds)


class RateLimiter:
    def __init__(self, limits=LIMITS):
        self.limits = limits
        self.calls = collections.deque()

    def wait(self):
        while True:
            now = time.monotonic()
            longest = max(w for _, w in self.limits)
            while self.calls and now - self.calls[0] > longest:
                self.calls.popleft()
            sleep_for = 0.0
            for max_calls, window in self.limits:
                recent = [t for t in self.calls if now - t < window]
                if len(recent) >= max_calls:
                    sleep_for = max(sleep_for, window - (now - recent[0]) + 0.05)
            if sleep_for <= 0:
                self.calls.append(now)
                return
            time.sleep(sleep_for)


class RiotClient:
    def __init__(self, api_key=None, region="americas", max_retries=5):
        self.api_key = api_key or os.environ["RIOT_API_KEY"]
        self.base = f"https://{region}.api.riotgames.com"
        self.session = requests.Session()
        self.session.headers["X-Riot-Token"] = self.api_key
        self.limiter = RateLimiter()
        self.max_retries = max_retries

    def get(self, path, params=None):
        for attempt in range(1, self.max_retries + 1):
            self.limiter.wait()
            try:
                r = self.session.get(self.base + path, params=params, timeout=15)
            except requests.RequestException:
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                time.sleep(int(r.headers.get("Retry-After", 2 ** attempt)))
                continue
            if r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            r.raise_for_status()  # 4xx other than 429: a real error, don't retry
        raise RuntimeError(f"gave up after {self.max_retries} attempts: {path}")

    def puuid_by_riot_id(self, name, tag):
        return self.get(f"/riot/account/v1/accounts/by-riot-id/{name}/{tag}")["puuid"]

    def match_ids(self, puuid, count=20, queue=420):
        return self.get(f"/lol/match/v5/matches/by-puuid/{puuid}/ids",
                        params={"count": count, "queue": queue})

    def match(self, match_id):
        return self.get(f"/lol/match/v5/matches/{match_id}")

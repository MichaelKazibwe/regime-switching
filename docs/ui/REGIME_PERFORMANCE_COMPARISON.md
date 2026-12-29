# Local rendering measurements

| Chromium observation | Before | After |
|---|---:|---:|
| Sign-in click to visible first daily model figure | 1,869 ms | 1,576 ms |
| Uncompressed generated shell | 389,101 bytes | 417,511 bytes |

The measured interval includes authentication, local network and data access. These individual samples were taken at different system loads. The 293 ms difference is not a benchmark of sustained improvement. The shell grew 28,410 bytes (7.3%) with additional local controls, styles and chart code. No new font, analytics or third-party UI requests were introduced.

The daily model, weekly proposals and dated signal are distinct reads. Home does not eagerly request the full research payload. The comparison requests it on user action. Concurrent research reads share an in-flight promise that is discarded on settlement. No cross-user data cache was added. The historical canvas redraws on animation frames and size changes. Browser runs were sequential with numerical threads limited. Test-results JSON records the shell hashes, timings and session checks. The first Firefox launch could not use the system profile and was repeated using a temporary MOZ_APP_DATA directory.

The repeatable Chromium verifier recorded 1,104 ms in a later run. The timer includes the revision check and the interval until the daily figures are visible. System load and caching differed between runs. The reported numbers are observations, not service-level targets.

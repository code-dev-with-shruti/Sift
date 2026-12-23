# System design basics

- Load balancer spreads requests across servers. Round robin or least connections.
- Cache hot reads. Decide how entries expire and who invalidates them.
- Database replicas help reads, sharding helps writes.
- A message queue absorbs spikes and lets slow work happen later.
- CAP theorem: during a network partition choose consistency or availability.

Practice prompt: design a URL shortener. Estimate reads per second, pick a key length, plan for collisions.

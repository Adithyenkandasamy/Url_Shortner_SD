# LinkedIn Post

🚀 Built and deployed a production-oriented URL Shortener with FastAPI, PostgreSQL, Redis, Docker, Kubernetes, and Azure.

This project gave me hands-on experience designing a stateless backend that can scale horizontally behind Kubernetes:

✅ FastAPI with asynchronous SQLAlchemy and `asyncpg`
✅ PostgreSQL persistence with Alembic migrations
✅ Redis cache-aside redirects, negative caching, rate limiting, and Redis Streams
✅ Separate analytics worker for asynchronous click processing
✅ Dockerized local development with Compose
✅ Azure Kubernetes Service deployment with a public LoadBalancer service
✅ Kubernetes HPA configured for 2–10 API replicas
✅ Readiness/liveness probes, graceful termination, and PodDisruptionBudget
✅ GitHub Actions CI/CD with automated tests and container publishing to Azure Container Registry
✅ Async load-testing scripts reporting throughput and p50/p95/p99 latency

The most valuable lesson was that application scaling is only one part of the problem. PostgreSQL write capacity, Redis cache behavior, connection pooling, node capacity, and the load generator itself all affect the final result.

I also learned to report performance honestly. The current AKS baseline reached approximately 297 reads/second and 204 writes/second in separate tests. The 10,000-read/second and 1,000-write/second goals remain engineering targets that require further database tuning, pre-warmed capacity, distributed load generation, and measured validation.

This project strengthened my understanding of:

• Distributed systems design
• Cloud deployment and Kubernetes operations
• Caching and asynchronous processing
• CI/CD and secret management
• Performance testing and bottleneck analysis

Repository: [add your GitHub repository link here]

#FastAPI #Python #PostgreSQL #Redis #Docker #Kubernetes #Azure #AKS #DevOps #BackendDevelopment #SystemDesign #PerformanceEngineering

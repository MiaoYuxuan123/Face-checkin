# Check-in Concurrency Implementation Plan

> **For agentic workers:** Implement this plan in the current session with tests before production changes.

**Goal:** Bound concurrent face operations, reject overload, and share FRS/IP rate limits across processes on one ECS.

**Architecture:** A fixed thread pool accepts a bounded number of face tasks while preserving synchronous API responses. SQLite transactions provide atomic rolling-window counters shared by all local Uvicorn workers. The Huawei adapter checks the shared limiter before every FRS call.

**Tech Stack:** Python standard library, FastAPI, SQLite, Huawei Cloud SDK.

**Spec:** `docs/人脸签到系统-完整设计文档.md`, high-concurrency section.

## Tasks

- [x] Add failing unit tests for queue saturation and cross-instance rate limits.
- [x] Implement `backend/concurrency.py` bounded worker pool and SQLite rate limiter.
- [x] Add failing API tests for overload and per-IP rate limit.
- [x] Route FRS operations through the pool; limit every SDK call and public check-ins.
- [x] Surface retry messages through the existing error UI and document configuration and single-host scope.
- [x] Run unit/API tests, syntax checks, and review diff.

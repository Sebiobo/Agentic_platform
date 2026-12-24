# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Licență evaluators now — viewing a live demo and screenshots, judging whether a brief turns into a planned, built application. Real clients later: people who describe an application idea in words and want it planned and built for them.

## Product Purpose

BuildAI is a full-stack application generator. A user describes an idea ("What are we building today?"), the system turns the conversation into a project plan, and then builds the application. Success for the current audience is a demo that reads as premium and credible; for later clients, a usable path from idea to planned project to build.

## Positioning

The mechanism is sequential and visible: describe idea -> converse/plan -> build. The plan is a first-class, inspectable step between the prompt and the build, not a hidden AI utterance. (Inferred from the explicit brief for this run; no separate interview.)

## Operating Context

Desktop-first web app evaluated live and via screenshots; mobile widths (390px) must also hold. Authenticated interiors are task surfaces (operate); the public first viewport must persuade a cold viewer in seconds.

## Capabilities and Constraints

- Existing routes, content, function, and factual copy are preserved in the redesign; only the visual world changes. Routes include `/`, `/signin`, `/signup`.
- Frontend is React + TypeScript + Vite under `frontend/`; CSS Modules per component; shared tokens in `frontend/src/styles/tokens.css`; `apiFetch` for API calls (per AGENTS.md).
- Dark ground is pinned by the approved plan; the accent color is a new committed choice for this run.
- No invented claims, stats, customers, pricing, or capabilities. No new dependencies.

## Brand Commitments

Name: BuildAI. Pinned by brief: dark ground retained; one committed new accent replacing the previous monochrome white accent; boldness concentrated in the hero/PromptBox first viewport, interiors disciplined.

## Evidence on Hand

Live demo and screenshots are the proof for evaluators. No testimonials, customer logos, or metrics exist — none may be invented.

## Product Principles

- Show the mechanism (idea -> plan -> build), don't just claim it.
- One focal premium object per surface; restraint elsewhere.
- Factual copy stays factual; the interface earns trust by precision.

## Accessibility & Inclusion

Normal text contrast >= 4.5:1, large text >= 3:1; visible focus; `prefers-reduced-motion` respected; touch targets toward 44px where density allows.

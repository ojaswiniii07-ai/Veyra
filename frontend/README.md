# Veyra · Signal Atlas

The React app shares an origin with FastAPI; browser credentials, reports and images are not copied into local storage. Only the decorative-motion preference is stored there. Start the integrated app from the project root with `npm --prefix frontend ci` and `./bin/veyra-local`. The no-build version is `/ui/`.

For frontend development `npm run dev` here proxies API, schema, docs and fallback requests to the local backend (`VEYRA_DEV_API_PORT`, default 8000). Build: `npm run build`; lint: `npm run lint`. Production assets are served by FastAPI.

- `src/components/FilmViewer.tsx`: interactive teaching artwork; never model output.
- `src/hooks/`: optional GSAP/ScrollTrigger and Lenis. Only fine-pointer, motion-enabled overview/academy screens load the animation code. Research, access, touch, keyboard navigation and reduced-motion settings retain native behavior.
- `src/workspace/`, `src/api.ts`: role-checked requests for readiness, analysis, saved reports, cases and references. No mock predictions or client-assigned identities.
- [Audit, design direction, verification](../docs/interface-audit.md) · [API and deployment runbook](../docs/workspace.md)

import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'
import { workspaceDevProxy } from './workspaceDevProxy.ts'

export default defineConfig({
  server: { host: 'localhost' },
  preview: { host: 'localhost' },
  plugins: [
    workspaceDevProxy(),
    react(),
    tailwindcss(),
    {
      // A marker in source HTML alone can label a legacy/demo bundle by mistake.
      // Stamp only a production bundle that actually contains all connected routes.
      name: 'veyra-connected-routes',
      apply: 'build',
      transformIndexHtml: {
        order: 'post',
        handler(_html, { bundle }) {
          const modules = Object.values(bundle ?? {}).flatMap((item) =>
            item.type === 'chunk' ? Object.keys(item.modules) : [],
          )
          const required = [
            '/src/api.ts',
            '/workspace/ResearchWorkspace.tsx',
            '/workspace/PatientGuide.tsx',
            '/workspace/WorkspaceCatalog.tsx',
          ]
          if (
            required.some((suffix) => !modules.some((id) => id.endsWith(suffix))) ||
            modules.some((id) => /\/pages\/(Clinical|Patient)\.tsx$/.test(id))
          ) {
            throw new Error(
              'Connected research routes are missing or a legacy demo is routed. Not marking this build as usable.',
            )
          }
          return [
            {
              tag: 'meta',
              attrs: { name: 'veyra-api-contract', content: 'research-v3-provenance' },
              injectTo: 'head',
            },
          ]
        },
      },
    },
  ],
})

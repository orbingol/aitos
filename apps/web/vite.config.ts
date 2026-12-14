import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';

const port = Number(process.env.FRONTEND_PORT || 3001);
const backendUrl = process.env.BACKEND_URL || 'http://localhost:3000';
const usePolling = process.env.VITE_USE_POLLING === 'true';
// Same pretend version Compose/CI pass for the Python package (git tag without v).
process.env.VITE_APP_VERSION =
	process.env.VITE_APP_VERSION?.trim() ||
	process.env.SETUPTOOLS_SCM_PRETEND_VERSION?.trim() ||
	'0.0.0.dev0';

const proxy = {
	'/api': {
		target: backendUrl,
		changeOrigin: true
	}
};

export default defineConfig({
	plugins: [
		tailwindcss(),
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			adapter: adapter({
				fallback: 'index.html'
			})
		})
	],
	resolve: process.env.VITEST
		? {
				conditions: ['browser']
			}
		: undefined,
	server: {
		host: true,
		// Playwright calls the dev server by the Compose service name.
		allowedHosts: true,
		port,
		proxy,
		watch: usePolling ? { usePolling: true } : undefined
	},
	preview: {
		host: true,
		allowedHosts: true,
		port,
		proxy
	},
	test: {
		environment: 'jsdom',
		include: ['src/**/*.{test,spec}.{js,ts}'],
		coverage: {
			provider: 'v8',
			reporter: ['text', 'json', 'html'],
			include: ['src/lib/**', 'src/routes/**'],
			exclude: ['src/lib/components/ui/**', 'src/lib/api/schema.d.ts'],
			thresholds: {
				lines: 85,
				branches: 80
			}
		}
	}
});

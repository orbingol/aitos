import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const specPath = join(root, '../../contracts/openapi.yaml');
const outPath = join(root, 'src/lib/api/schema.d.ts');

mkdirSync(dirname(outPath), { recursive: true });

function generate(spec) {
	const result = spawnSync('npx', ['--yes', 'openapi-typescript@7.13.0', spec, '-o', outPath], {
		stdio: 'inherit'
	});
	return result.status === 0;
}

if (generate(specPath)) {
	process.exit(0);
}

const dir = mkdtempSync(join(tmpdir(), 'aitos-openapi-'));
const copyPath = join(dir, 'openapi.yaml');
const text = readFileSync(specPath, 'utf8').replace(/^openapi:\s*3\.2\.0\s*$/m, 'openapi: 3.1.0');
writeFileSync(copyPath, text);
const ok = generate(copyPath);
rmSync(dir, { recursive: true, force: true });
if (!ok) {
	process.exit(1);
}
console.error('openapi-typescript rejected OpenAPI 3.2.0; generated types from a 3.1.0 copy');
